# Java pull requests — caller-visible changes and preservation checks

## Objective

Compare each shipped public entry immediately before and after its merged change. Each claim gives a finite observation on the two revisions. Source and test assertions supply evidence for the predictions. Runtime results remain open.

The submission lists bare PR URLs. It supplies no Proof Workflow comparison record or setup request path for these pairs. The submitted head identifies the contributor’s change. The target tip is the separately reported base-branch revision. The comparison for each case uses the landed history.

## apache/commons-io#932 · commons-io #932 — Skip exactly the remaining characters when a long count would overflow

**Change and revisions.** Prevent CharSequenceReader skip overflow. Merged. Compare parent `841736875c179084964a688753c3857003e709a1` with landed `8b35938f980905e35a0f5274d0afaf5f2d5e2bd9`. Submitted head `5a89e679e5651da7a11b8910eed371922b5977aa`. Target tip `841736875c179084964a688753c3857003e709a1`. [PR](https://github.com/apache/commons-io/pull/932) · [Immutable comparison](https://github.com/apache/commons-io/compare/841736875c179084964a688753c3857003e709a1...8b35938f980905e35a0f5274d0afaf5f2d5e2bd9)

**Public scenario.** Construct a fresh `CharSequenceReader("abc")`, read `a` then `b`, and call `mark(0)`. Record the return from `skip(n)`, the next character or EOF, and the character read after `reset()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-io#932.1 · Intent | Use `n = Long.MAX_VALUE` at index 2. | Parent: −1 skipped, then `b`. Landed: 1 skipped, then EOF. Reset yields `c` on both. | Only one character remains. On the parent, adding the request to index 2 wraps and narrowing the result yields index 1. | A different count, next character, or restored position. |
| apache/commons-io#932.2 · Variation | Change only the request to `Long.MAX_VALUE - 1`. | Parent: −2 skipped, then `a`. Landed: 1 skipped, then EOF. Reset still yields `c`. | The overflowing parent sum now narrows to zero. The remaining extent stays one. | The parent returns −1 again, or the landed reader rewinds. |
| apache/commons-io#932.3 · Control | From the same mark request exactly 1. | Both return 1, reach EOF and reset to `c`. | The exact remaining distance fits in both arithmetic types. | A wrong count or position on either pin. |
| apache/commons-io#932.4 · Challenge | Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read. | Both return 0 while the cursor lies beyond the current end. After regrowth the next character is `c`. | Changing the backing length does not move the saved cursor. Regrowth makes its position observable. | A zero count followed by `b` or EOF after regrowth. |

**Evidence and limits.** The PR reports the maximum-count example. The pinned tests exercise large requests, subsequences, reset, and a shrinking sequence. The adjacent-count parent result follows from Java long and int arithmetic. A count assertion alone misses cursor corruption.

**Technical notes.** Commons IO root Maven module. The fixture uses only the shipped reader and JDK character sequences.

**Sources.** [CharSequenceReader.java](https://github.com/apache/commons-io/blob/8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/src/main/java/org/apache/commons/io/input/CharSequenceReader.java) · [CharSequenceReaderTest.java](https://github.com/apache/commons-io/blob/8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/src/test/java/org/apache/commons/io/input/CharSequenceReaderTest.java) · [pom.xml](https://github.com/apache/commons-io/blob/8b35938f980905e35a0f5274d0afaf5f2d5e2bd9/pom.xml)

## google/gson#3035 · gson #3035 — Preserve finite arbitrary-precision numbers when writing a JSON tree

**Change and revisions.** fix: JsonTreeWriter accepts finite BigDecimal/BigInteger like JsonWriter. Merged. Compare parent `c22b2dcf2a287da45d1d341dc3144cbdfa26fafc` with landed `fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab`. Submitted head `a704dc44291a1a7ad1a872b32096cb43a889cab8`. Target tip `a5514c85ca15c3fe86d60b301f6f21287c74c39f`. [PR](https://github.com/google/gson/pull/3035) · [Immutable comparison](https://github.com/google/gson/compare/c22b2dcf2a287da45d1d341dc3144cbdfa26fafc...fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab)

**Public scenario.** Use a public `TypeAdapter<Number>` whose write method sets the supplied JsonWriter to STRICT and calls `value(Number)`; implement read by reading a decimal. Call `toJsonTree` and inspect the returned primitive as a number and as an exact BigDecimal. The same adapter can write to a StringWriter through a public JsonWriter.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| google/gson#3035.1 · Intent | Pass `new BigDecimal("1E400")` to the adapter. | Parent throws IllegalArgumentException during the write. Landed returns a numeric primitive exactly equal in value to 10⁴⁰⁰, with text `1E+400`. | The decimal is finite by construction. Only its double conversion is infinite. | Rejection on the merge, a quoted string, or any loss of magnitude. |
| google/gson#3035.2 · Variation | Change only the exponent from 400 to 308. | Both return a number with text `1E+308` and the exact decimal magnitude. | 10³⁰⁸ fits within the finite double range. | Either pin rejects or returns a rounded decimal. |
| google/gson#3035.3 · Control | Supply Double.POSITIVE_INFINITY in STRICT mode. | Both throw IllegalArgumentException. | Infinity has no JSON number literal. | Either call returns a tree number. |
| google/gson#3035.4 · Challenge | Use BigInteger.TEN.pow(400). Write it through both the tree and text APIs and parse the resulting numbers as BigInteger. | The text path preserves the integer on both. The parent tree rejects it. On the merge both readbacks equal the original integer. | Integer exponentiation supplies the exact reader-independent oracle. | The merged tree returns a string or differs from the integer parsed from the text. |
| google/gson#3035.5 · Remaining defect | Use a custom Number with mathematical value 10⁴⁰⁰, `toString()` returning `"1e400"`, and doubleValue returning positive infinity. Compare strict text and tree writes. | Predict both revisions accept the finite numeric literal on the text path and reject it on the tree path. | The streaming writer validates other Number subclasses by their textual grammar. The tree exemption names just two classes. | The tree accepts the custom number or the strict text writer rejects this valid literal. |

**Evidence and limits.** The submitted tests instantiate the internal JsonTreeWriter and cover BigDecimal and BigInteger. The public adapter dispatch and custom Number comparison extend their scope. A rendered string alone cannot distinguish a numeric tree node from a string containing digits.

**Technical notes.** Maven gson module. Use an adapter with a Number-typed argument so overload resolution chooses value(Number). Keep strictness explicit on both writers.

**Sources.** [JsonTreeWriter.java](https://github.com/google/gson/blob/fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab/gson/src/main/java/com/google/gson/internal/bind/JsonTreeWriter.java) · [JsonTreeWriterTest.java](https://github.com/google/gson/blob/fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab/gson/src/test/java/com/google/gson/internal/bind/JsonTreeWriterTest.java) · [pom.xml](https://github.com/google/gson/blob/fdb93ae603b2f0fe47a3e510e2e3ede6e159a2ab/gson/pom.xml)

## spring-projects/spring-framework#37593 · spring-framework #37593 — Reject an AND expression with an operand missing at either end

**Change and revisions.** Reject profile expressions with missing operators or operands. Merged. Compare parent `4b0880ef1b639c24cee7e27663d6a62af73df031` with landed `02ae0d4790499ae81c66020f1fbaa1a5855234c4`. Submitted head `72eec43b2db78f8f3a1b2eb72c7ff2b471a4e436`. Target tip `62c0f6f59e6be8cd4f20046cceceb5b31f56f63c`. [PR](https://github.com/spring-projects/spring-framework/pull/37593) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/4b0880ef1b639c24cee7e27663d6a62af73df031...02ae0d4790499ae81c66020f1fbaa1a5855234c4)

**Public scenario.** Pass an expression to `Profiles.of` and record whether construction throws IllegalArgumentException. If it succeeds, call `matches` first with only dev active, then with no profiles active.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37593.1 · Intent | Use `"dev &"`. | Parent constructs a predicate with results [true,false]. Landed rejects the expression during construction. | A binary conjunction requires a right operand. The parent merges a single parsed predicate unchanged. | A landed predicate, or a parent predicate with a different truth table. |
| spring-projects/spring-framework#37593.2 · Variation | Reverse only the token order to `"& dev"`. | Parent again yields [true,false]. Landed rejects the missing left operand at construction. | Moving the same operator exchanges the missing operand’s side. | Either revision treats the reversed case differently from this prediction. |
| spring-projects/spring-framework#37593.3 · Control | Use `"dev & !prod"`. | Both construct a predicate and yield [true,false]. With dev and prod both active it returns false. | The truth table follows conjunction and negation. | Rejection or any different truth value. |
| spring-projects/spring-framework#37593.4 · Challenge | Use `"dev !prod"`, then, if constructed, pass a predicate that never reports an active profile. | Parent returns true because it implicitly combines alternatives. Landed rejects before the supplied predicate can be called. | With both names false, dev OR NOT prod is true. An explicit operator is required between operands. | The merged expression participates in selection or the parent yields false. |
| spring-projects/spring-framework#37593.5 · Remaining defect | Use `"dev &&& prod"`, with both names active. | Predict both accept and match. The landed parser deliberately accepts the doubled operator, but the same branch also admits a third adjacent operator. | Three ampersands exceed both the documented single operator and the doubled spelling covered by the test. | A construction-time rejection on the merge refutes this residual grammar prediction. |

**Evidence and limits.** ProfilesTests records malformed leading, trailing and adjacent terms, and covers doubled operators. The triple-operator outcome is inferred from the repeated AND branch. A valid profile fixture alone cannot distinguish the parsers.

**Technical notes.** Spring Framework spring-core Gradle module. A predicate over two names suffices. No annotation scan or application context is necessary.

**Sources.** [ProfilesParser.java](https://github.com/spring-projects/spring-framework/blob/02ae0d4790499ae81c66020f1fbaa1a5855234c4/spring-core/src/main/java/org/springframework/core/env/ProfilesParser.java) · [ProfilesTests.java](https://github.com/spring-projects/spring-framework/blob/02ae0d4790499ae81c66020f1fbaa1a5855234c4/spring-core/src/test/java/org/springframework/core/env/ProfilesTests.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/02ae0d4790499ae81c66020f1fbaa1a5855234c4/spring-core/spring-core.gradle)

## jhy/jsoup#2596 · jsoup #2596 — Decode legacy named references before attribute punctuation

**Change and revisions.** Decode named entities before - and _ in attributes. Merged. Compare parent `444c5a5d9ebf958aa5e834841455bf74384b9297` with landed `cd22c55b4628e5bc4d02d46973df7cc57cd2493d`. Submitted head `f59fa715f93ec8e84dec98255dfbcf2b7882afea`. Target tip `444c5a5d9ebf958aa5e834841455bf74384b9297`. [PR](https://github.com/jhy/jsoup/pull/2596) · [Immutable comparison](https://github.com/jhy/jsoup/compare/444c5a5d9ebf958aa5e834841455bf74384b9297...cd22c55b4628e5bc4d02d46973df7cc57cd2493d)

**Public scenario.** Call Parser.unescapeEntities(input, true) on an in-memory HTML attribute value. Observe the entire returned UTF-16 string, including the character immediately following the reference.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| jhy/jsoup#2596.1 · Intent | Pass `"&copy-"`. | Parent returns the literal `&copy-`. Landed returns `©-`. | HTML’s historical attribute exception for a missing semicolon applies before an ASCII alphanumeric or equals sign. A hyphen satisfies neither condition. | The reference remains spelled out on the merge or the hyphen disappears. |
| jhy/jsoup#2596.2 · Variation | Replace only the following hyphen with underscore. | Parent returns `&copy_`. Landed returns `©_`. | Underscore is likewise outside the attribute exception. | The two punctuation cases disagree about decoding. |
| jhy/jsoup#2596.3 · Control | Use `"&copy="` as the full attribute value. | Both preserve the literal `&copy=`. | Equals triggers the semicolonless attribute exception. | Either call yields a copyright sign. |
| jhy/jsoup#2596.4 · Challenge | Parse `<a title="&copy-">&copy-</a>` with Jsoup.parse, then read attr("title") and text() in that order. | Parent gives [`&copy-`, `©-`]. Landed gives [`©-`, `©-`]. | Text context has no attribute exception. Reading the parsed DOM checks tokenizer state and both consumers. | Decoding only works through the standalone unescaper or damages the text node. |

**Evidence and limits.** Issue #2588 and the pinned ParserTest and HtmlParserTest cover punctuation and equals in the two contexts. A semicolon-terminated entity is accepted by both revisions and would miss this change.

**Technical notes.** jsoup root Maven module. Use the HTML parser and literal attribute, with no URL resolution or network.

**Sources.** [Tokeniser.java](https://github.com/jhy/jsoup/blob/cd22c55b4628e5bc4d02d46973df7cc57cd2493d/src/main/java/org/jsoup/parser/Tokeniser.java) · [HtmlParserTest.java](https://github.com/jhy/jsoup/blob/cd22c55b4628e5bc4d02d46973df7cc57cd2493d/src/test/java/org/jsoup/parser/HtmlParserTest.java) · [ParserTest.java](https://github.com/jhy/jsoup/blob/cd22c55b4628e5bc4d02d46973df7cc57cd2493d/src/test/java/org/jsoup/parser/ParserTest.java) · [pom.xml](https://github.com/jhy/jsoup/blob/cd22c55b4628e5bc4d02d46973df7cc57cd2493d/pom.xml) · [Issue #2588](https://github.com/jhy/jsoup/issues/2588)

## apache/commons-collections#696 · commons-collections #696 — Preserve the switch map and its first-match priority

**Change and revisions.** Do not mutate the input map in SwitchTransformer.switchTransformer. Merged. Compare parent `970c4da2ad02562d82a6047088e1828e13413ca0` with landed `95283b08ea1ec83b09b4bb8ae0c8004da5476b8d`. Submitted head `1b44759bdce8c7a7ae68241f490b2d824e2a7762`. Target tip `cb4886d6fd6a23175558ba93ef01b420b4556a5f`. [PR](https://github.com/apache/commons-collections/pull/696) · [Immutable comparison](https://github.com/apache/commons-collections/compare/970c4da2ad02562d82a6047088e1828e13413ca0...95283b08ea1ec83b09b4bb8ae0c8004da5476b8d)

**Public scenario.** Create a LinkedHashMap with two distinguishable predicates A and B that both match "x" and transformers returning their labels. Insert the null default returning "D". Call SwitchTransformer.switchTransformer(map), transform "x" and a nonmatch, then read the original map in iteration order.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-collections#696.1 · Intent | Insert entries in order A, B, null. | Both produce ["A","D"]. The parent leaves keys [A,B]. The merge leaves [A,B,null] with the identical default transformer. | LinkedHashMap preserves insertion order. A switch dispatches to the first match and treats null as the fallback. | A different selection, missing merged entry or replaced fallback. |
| apache/commons-collections#696.2 · Variation | Reverse only the order of the two ordinary entries. | Results become ["B","D"] on both. Keys after construction are [B,A] on the parent and [B,A,null] on the merge. | Only first-match priority changed. | B fails to win or the merged map changes order. |
| apache/commons-collections#696.3 · Control | Use an empty mutable LinkedHashMap. | Both construct a transformer returning null on "x", leaving the map empty. | There is neither a selected case nor a default. | An exception, an added entry, or a non-null result. |
| apache/commons-collections#696.4 · Challenge | Pass Collections.unmodifiableMap over the original ordered map. | Parent throws UnsupportedOperationException during construction. Merged construction and both transformations succeed and the underlying keys remain [A,B,null]. | Changing writability changes neither mapping nor iteration order. | The merge requires remove support, or accepts the map but loses its default. |
| apache/commons-collections#696.5 · Remaining defect | Use a TreeMap with a null-safe comparator sorting two distinct predicates by ID 1 then 2. Both match "x" and compare equal by Object.equals/hashCode. Entries map to "first" and "second". | Parent iterates both ordered keys and returns "first". Predict the merge returns "second" because copying into LinkedHashMap coalesces these keys. | TreeMap identifies keys by its comparator and defines that iteration order even when inconsistent with equals. Hash-based copies use equals. | Both original mappings survive switch construction and the merged call returns "first". |

**Evidence and limits.** The pinned regression checks map size. The landed implementation copies the entries into a LinkedHashMap, then removes the default from the copy. The dispatch, read-only view and comparator-key predictions test effects beyond size.

**Technical notes.** Commons Collections root Maven module. Use org.apache.commons.collections4.Predicate and Transformer. Give the sorted-map comparator an explicit null policy for the parent’s remove(null) call.

**Sources.** [SwitchTransformer.java](https://github.com/apache/commons-collections/blob/95283b08ea1ec83b09b4bb8ae0c8004da5476b8d/src/main/java/org/apache/commons/collections4/functors/SwitchTransformer.java) · [SwitchTransformerMapMutatesTest.java](https://github.com/apache/commons-collections/blob/95283b08ea1ec83b09b4bb8ae0c8004da5476b8d/src/test/java/org/apache/commons/collections4/functors/SwitchTransformerMapMutatesTest.java) · [pom.xml](https://github.com/apache/commons-collections/blob/95283b08ea1ec83b09b4bb8ae0c8004da5476b8d/pom.xml)

## google/gson#3130 · gson #3130 — Propagate the reader’s checked exception through a tree adapter

**Change and revisions.** Preserve checked I/O failures in tree type adapters. Merged. Compare parent `6c06cbc679fc088fbc36117c9e45244b6b1fe9c4` with landed `c616243d1d78c0466b53be39f893094ebb7c6918`. Submitted head `add7f8cffed473729588325eae3451659448e535`. Target tip `854c8255b625cf1e13c701a83ea9ccb4caaa576a`. [PR](https://github.com/google/gson/pull/3130) · [Immutable comparison](https://github.com/google/gson/compare/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4...c616243d1d78c0466b53be39f893094ebb7c6918)

**Public scenario.** Register a JsonDeserializer for a marker class with GsonBuilder, obtain its TypeAdapter via getAdapter, and count deserializer calls. Feed adapter.fromJson(Reader) a Reader that serves a short prefix and then throws the same preallocated SocketTimeoutException on every read.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| google/gson#3130.1 · Intent | Use the incomplete prefix `{"value":` and then the sentinel. | Parent throws JsonIOException whose cause is the sentinel. Landed throws the identical checked sentinel. The deserializer receives no tree on either. | The failure occurs while reading the tree. The Reader and public adapter both declare IOException. | Any replacement exception, dropped cause, or invocation of the deserializer on incomplete input. |
| google/gson#3130.2 · Variation | Change only the prefix to the empty string, keeping the throwing Reader. | Parent wraps the same sentinel. Landed throws it directly, with zero deserializer calls on both. | A read failure before the first token is still an I/O failure. It is distinct from a successful EOF read. | The merge returns null as if the Reader had reached normal EOF. |
| google/gson#3130.3 · Control | Use an ordinary StringReader containing only `[`, ending normally. | Both throw JsonSyntaxException with an EOFException cause while reading the unfinished array. | Truncated syntax is classified separately from the stream’s sentinel failure. | Either returns a tree, or the merged adapter leaks the raw EOFException here. |
| google/gson#3130.4 · Challenge | Supply valid input `1`; let the registered deserializer throw its own JsonIOException wrapping an IOException. | Both propagate the identical application-created JsonIOException, after exactly one callback. | The operation that failed is the user callback, after tree reading completed. | The merge unwraps or replaces this exception as well. |

**Evidence and limits.** Issue #1907 identifies the checked exception expected at the adapter boundary. TreeTypeAdaptersTest records empty and partial prefixes, syntax EOF, and a callback failure. A catch-all checking only that a read failed cannot classify these outcomes.

**Technical notes.** Maven gson module. The failing Reader and sentinel are in-memory objects. No socket or timeout clock is necessary.

**Sources.** [TreeTypeAdapter.java](https://github.com/google/gson/blob/c616243d1d78c0466b53be39f893094ebb7c6918/gson/src/main/java/com/google/gson/internal/bind/TreeTypeAdapter.java) · [TreeTypeAdaptersTest.java](https://github.com/google/gson/blob/c616243d1d78c0466b53be39f893094ebb7c6918/gson/src/test/java/com/google/gson/functional/TreeTypeAdaptersTest.java) · [pom.xml](https://github.com/google/gson/blob/c616243d1d78c0466b53be39f893094ebb7c6918/gson/pom.xml) · [Issue #1907](https://github.com/google/gson/issues/1907)

## FasterXML/jackson-core#1818 · jackson-core #1818 — Keep the exact integer available after reading its double approximation

**Change and revisions.** Fix number accessor results depending on access order (fix #1814). Merged. Compare parent `fe1625a9d56849b459501488c484343e767ac2ab` with landed `dfd3a5f6f09810759836313530d3fcf2d36e0789`. Submitted head `d1d4a8ec302f082fe34a7c2c99586dc3d73ea99c`. Target tip `fe1625a9d56849b459501488c484343e767ac2ab`. [PR](https://github.com/FasterXML/jackson-core/pull/1818) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/fe1625a9d56849b459501488c484343e767ac2ab...dfd3a5f6f09810759836313530d3fcf2d36e0789)

**Public scenario.** Use new JsonFactory().createParser on the string 123456789012345678901234567890. Advance once to VALUE_NUMBER_INT, call getNumberType() and check BIG_INTEGER. On that same token observe both getter results in the specified order. Let N be the JDK BigInteger constructed directly from the literal, and D = N.doubleValue().

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1818.1 · Intent | Call getDoubleValue() first, then getBigIntegerValue(). | Parent gives D, then IllegalStateException. Landed gives D, then N exactly. | Issue #1814 reports the failure. Only the approximation may round. It cannot supply the lost integer digits. | The exact getter throws or returns a rounded integer on the merge. |
| FasterXML/jackson-core#1818.2 · Variation | Reverse only the two getter calls after getNumberType(). | Both give N first, then D. | The parent can convert a materialized BigInteger to double. The reverse conversion cannot reconstruct the literal. | Either pin fails or either value differs from its independently constructed oracle. |
| FasterXML/jackson-core#1818.3 · Control | Keep the original order but parse 7, observing INT as its type. | Both give 7.0 then BigInteger.valueOf(7). | Seven is exactly representable in both domains. | An accessor changes the value of this small token. |
| FasterXML/jackson-core#1818.4 · Challenge | Read the ASCII array [N,7], with N replaced by the decimal digits above. On the first integer call the original getter sequence, catching any failure. Advance and repeat on 7. | Parent fails only on the first exact getter. Landed returns N there. Both next tokens give INT, 7.0 and exact 7, followed by END_ARRAY. | The second token has independent lexical text and type. Retaining the first token’s text too long could make a single-token test pass. | Stale digits, stale type or a wrong token boundary on the second number. |

**Evidence and limits.** The issue records the single-token exception. NumberDeferredAccess1814Test checks numeric access permutations on blocking and nonblocking parsers. The two-token public challenge tests invalidation as well as preservation.

**Technical notes.** Jackson Core 2.x Maven root, com.fasterxml.jackson.core API. Use fresh parsers per history and the default numeric settings.

**Sources.** [ParserBase.java](https://github.com/FasterXML/jackson-core/blob/dfd3a5f6f09810759836313530d3fcf2d36e0789/src/main/java/com/fasterxml/jackson/core/base/ParserBase.java) · [NumberDeferredAccess1814Test.java](https://github.com/FasterXML/jackson-core/blob/dfd3a5f6f09810759836313530d3fcf2d36e0789/src/test/java/com/fasterxml/jackson/core/read/NumberDeferredAccess1814Test.java) · [pom.xml](https://github.com/FasterXML/jackson-core/blob/dfd3a5f6f09810759836313530d3fcf2d36e0789/pom.xml) · [Issue #1814](https://github.com/FasterXML/jackson-core/issues/1814)

## vavr-io/vavr#3387 · vavr #3387 — Keep the outer iterator’s tail after probing a nested concatenation

**Change and revisions.** Fix ConcatIterator dropping subsequent iterables. Merged. Compare parent `8a8e055575e649bb53b7978a0ac565e3fccee20b` with landed `e57be79979c946de8bb66eace3b0d6e416ee36b8`. Submitted head `2c0a1f046ba6287881162d2cffd4fe48d37a9465`. Target tip `8a8e055575e649bb53b7978a0ac565e3fccee20b`. [PR](https://github.com/vavr-io/vavr/pull/3387) · [Immutable comparison](https://github.com/vavr-io/vavr/compare/8a8e055575e649bb53b7978a0ac565e3fccee20b...e57be79979c946de8bb66eace3b0d6e416ee36b8)

**Public scenario.** Use io.vavr.collection.Iterator.concat(List.of(1,2)) to create an inner iterator. Call hasNext once and require true. Pass that very iterator and List.of(3,4) to the static varargs concat. Drain the returned iterator by alternating hasNext and next, recording exact order and final exhaustion.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| vavr-io/vavr#3387.1 · Intent | Place the probed inner iterator first and the plain list second. | Parent emits [1,2] and stops. Landed emits [1,2,3,4] and stops. | hasNext does not consume an element. Flattening a one-chunk inner iterator must preserve the outer continuation. | An early false, repeated value or reordered tail on the merge. |
| vavr-io/vavr#3387.2 · Variation | Reverse only the two outer arguments, retaining the same initial probe. | Both emit [3,4,1,2] and stop. | The inner iterator now has no outer successor to lose. | The prefix or any inner value disappears or moves. |
| vavr-io/vavr#3387.3 · Control | Use the original outer order and leave the inner iterator unprobed. | Both emit [1,2,3,4]. | All four values are still queued when flattening begins. | An unprobed concatenation loses a chunk. |
| vavr-io/vavr#3387.4 · Challenge | Consume 1 via next() on the fresh inner iterator, then nest it first. | Parent emits [2]. Landed emits [2,3,4]. | One item was consumed. That changes only the remaining inner prefix, leaving both outer items due. | The merge replays 1 or omits any of the three outstanding values. |
| vavr-io/vavr#3387.5 · Remaining defect | Fully drain the single-chunk iterator and explicitly see hasNext() return false. Call its instance concat(List.of(3).iterator()) and drain the returned iterator. | Predict both yield [] despite the appended 3. | The override appends a cell but leaves the cached negative hasNext result in place. Concatenating an empty remainder with a singleton should produce [3]. | The returned iterator exposes 3 after the cached exhaustion. |

**Evidence and limits.** Issue #3386 reports loss after hasNext. IteratorTest covers peeking and consuming. Inspecting only the first inner item would reproduce the same answer on both revisions.

**Technical notes.** Vavr Maven vavr module. Distinguish the static varargs constructor from the instance concat in the last row. Keep each iterator confined to its own history.

**Sources.** [Iterator.java](https://github.com/vavr-io/vavr/blob/e57be79979c946de8bb66eace3b0d6e416ee36b8/vavr/src/main/java/io/vavr/collection/Iterator.java) · [IteratorTest.java](https://github.com/vavr-io/vavr/blob/e57be79979c946de8bb66eace3b0d6e416ee36b8/vavr/src/test/java/io/vavr/collection/IteratorTest.java) · [pom.xml](https://github.com/vavr-io/vavr/blob/e57be79979c946de8bb66eace3b0d6e416ee36b8/vavr/pom.xml) · [Issue #3386](https://github.com/vavr-io/vavr/issues/3386)

## apache/commons-collections#692 · commons-collections #692 — Retain the minimum multiplicity and report whether the receiver changed

**Change and revisions.** Fix AbstractMapBag.retainAll removing all copies when the other bag has more. Merged. Compare parent `e776a1cc9ac10a968c34fac26417fe95435c3ed0` with landed `eca074f6e218df3a1da6da24e302f6d50914870b`. Submitted head `0e3841ceb6c45ba2a3164ba598720b940e7a3d09`. Target tip `50241a5fbf40ade88c05c50ce096d3436daa18a4`. [PR](https://github.com/apache/commons-collections/pull/692) · [Immutable comparison](https://github.com/apache/commons-collections/compare/e776a1cc9ac10a968c34fac26417fe95435c3ed0...eca074f6e218df3a1da6da24e302f6d50914870b)

**Public scenario.** Create two mutable HashBag<String> instances, A with two copies of "p" and B with five. Hold them through the public Bag interface. Read the retainAll return, receiver count and size, and the unchanged argument count after each call on fresh bags.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-collections#692.1 · Intent | Apply A.retainAll(B). | Parent reports true and leaves A empty. Landed reports false and leaves both copies in A. B keeps five on both. | Multiset intersection keeps min(2,5) = 2. No entry needs removal in A. | A count of zero, or a true change flag with the original merged multiplicity. |
| apache/commons-collections#692.2 · Variation | Reverse only the direction, calling B.retainAll(A) with the same initial bags. | Both report true, leaving B with two and A with two. | min(5,2) is still two, but this receiver must lose three copies. | A false change flag, or either count differs from two. |
| apache/commons-collections#692.3 · Control | Start A with two copies and retain against an empty bag. | Both report true and leave an empty receiver. | The intersection with zero copies has zero copies. | Either keeps a copy or reports false. |
| apache/commons-collections#692.4 · Challenge | Use an ordinary List containing five "p" values as the retainAll argument. Read A’s count and size after the call and the original list length. | Parent reports true with count and size zero. Landed reports false with count and size two. The list still contains five entries. | The Collection overload constructs its counted argument. Supplying equal multiplicities through another public collection must agree with the bag case. | A result depends on the concrete type of the argument, or the argument is modified. |

**Evidence and limits.** The pinned AbstractBagTest checks counts for two different entries with larger multiplicity in the argument. A contains-only check misses a loss of one copy or a wrong change flag.

**Technical notes.** Commons Collections root Maven module. The Bag contract specifies cardinality. All observations are counts and flags so no hash iteration order is required.

**Sources.** [AbstractMapBag.java](https://github.com/apache/commons-collections/blob/eca074f6e218df3a1da6da24e302f6d50914870b/src/main/java/org/apache/commons/collections4/bag/AbstractMapBag.java) · [AbstractBagTest.java](https://github.com/apache/commons-collections/blob/eca074f6e218df3a1da6da24e302f6d50914870b/src/test/java/org/apache/commons/collections4/bag/AbstractBagTest.java) · [pom.xml](https://github.com/apache/commons-collections/blob/eca074f6e218df3a1da6da24e302f6d50914870b/pom.xml) · [Bag.java](https://github.com/apache/commons-collections/blob/eca074f6e218df3a1da6da24e302f6d50914870b/src/main/java/org/apache/commons/collections4/Bag.java)

## apache/commons-lang#1733 · commons-lang #1733 — Honor the sign of zero in the floating-point extrema

**Change and revisions.** Fix NumberUtils min/max varargs dropping the sign of zero. Merged. Compare parent `c3e09d34864d434ad671944d693d67ee07206cfc` with landed `aafee70bfdfc7617ed509b54e3971441a3a5f57d`. Submitted head `15004851afd22d657d74756016060eb8e4083802`. Target tip `c3e09d34864d434ad671944d693d67ee07206cfc`. [PR](https://github.com/apache/commons-lang/pull/1733) · [Immutable comparison](https://github.com/apache/commons-lang/compare/c3e09d34864d434ad671944d693d67ee07206cfc...aafee70bfdfc7617ed509b54e3971441a3a5f57d)

**Public scenario.** Pass a fresh double array to the public NumberUtils.max and min varargs overloads. Read each result with Double.doubleToRawLongBits. Below, +0 and −0 denote raw encodings 0x0000000000000000 and 0x8000000000000000.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-lang#1733.1 · Intent | Use the ordered pair [−0,+0] for both calls. | Parent (max,min) = (−0,−0). Landed = (+0,−0). | The parent’s strict comparisons keep the first equal value. JDK Math.max selects positive zero and Math.min selects negative zero. | The merged maximum has the sign bit set or its minimum loses that bit. |
| apache/commons-lang#1733.2 · Variation | Reverse only the array order to [+0,−0]. | Parent gives (+0,+0). Landed gives (+0,−0). | Reversing a tie changes which value the parent retains. The mathematical extrema are invariant under permutation. | A different merged sign after reversing the pair. |
| apache/commons-lang#1733.3 · Control | Supply the two finite values [−1,+1]. | Both yield (+1,−1), in (max,min) order. | Ordinary strict comparisons distinguish these inputs. | Any different returned pair. |
| apache/commons-lang#1733.4 · Challenge | Use float[] [−0f,+0f]. Chain each result into 1.0f/result and observe its signed infinity. | Parent yields (negative infinity,negative infinity). Landed yields (positive infinity,negative infinity). | IEEE floating division exposes the selected sign through downstream arithmetic independently of a raw-bits assertion. | The max or min reciprocal has the wrong sign. |

**Evidence and limits.** NumberUtilsTest asserts raw signed-zero bits for float and double in both orders. Ordinary == regards the two zeros as equal and can hide the regression.

**Technical notes.** Commons Lang root Maven module. Use explicit arrays to select the varargs paths; the fixed three-argument overloads already delegate to the JDK.

**Sources.** [NumberUtils.java](https://github.com/apache/commons-lang/blob/aafee70bfdfc7617ed509b54e3971441a3a5f57d/src/main/java/org/apache/commons/lang3/math/NumberUtils.java) · [NumberUtilsTest.java](https://github.com/apache/commons-lang/blob/aafee70bfdfc7617ed509b54e3971441a3a5f57d/src/test/java/org/apache/commons/lang3/math/NumberUtilsTest.java) · [pom.xml](https://github.com/apache/commons-lang/blob/aafee70bfdfc7617ed509b54e3971441a3a5f57d/pom.xml)

## spring-projects/spring-framework#37718 · spring-framework #37718 — Leave a file intact when it is copied onto itself

**Change and revisions.** Do not truncate the source in FileCopyUtils.copy(File, File) for the same file. Merged. Compare parent `ef3426f033060917e38d519c43dc47f30c036774` with landed `797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1`. Submitted head `6f60ca09d64e0f960d888dca9970b2b068a8380a`. Target tip `4cb62d893e09e23791d661e8d9b35aedee7006d0`. [PR](https://github.com/spring-projects/spring-framework/pull/37718) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/ef3426f033060917e38d519c43dc47f30c036774...797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1)

**Public scenario.** In a fresh disposable directory create `src` containing the three bytes `41 00 42` (hex), create a directory `sub`, and call `FileCopyUtils.copy(source.toFile(), destination.toFile())`. Record the returned byte count, then independently read both paths with `Files.readAllBytes`. Recreate the fixture before each observation.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37718.1 · Intent | Set destination to `src` itself. | Both return 0. The parent leaves `src` empty. The merge preserves all three original bytes. | An output stream opened on the input truncates the underlying file. The landed Javadoc defines self-copy as doing no work. | Either return differs from 0, or the parent retains or the merge loses any original byte. |
| spring-projects/spring-framework#37718.2 · Variation | Change only the destination spelling to `sub/../src`, with `sub` already present. | Parent returns 0 and empties the file. Merge returns 0 and both spellings still read `41 00 42`. | Traversing an existing directory then its parent resolves to the original file. | The result or final bytes depend on the alias on the merge. |
| spring-projects/spring-framework#37718.3 · Control | Set destination to a distinct, initially absent `dst`. | Both return 3 and both paths read `41 00 42`. | A normal copy transfers exactly the independently known three-byte payload. | Either destination is absent or different, the source changes, or the count is wrong. |
| spring-projects/spring-framework#37718.4 · Challenge | Set destination to a separate hard link to `src` in the same temporary filesystem. Verify identity with `Files.isSameFile` before calling. | Parent returns 0 and both names become empty. Merge returns 0 and both retain the original bytes. | The two names identify one underlying file even though normalizing their paths leaves two different strings. | On a filesystem supporting hard links, the merge changes either name’s contents. |

**Evidence and limits.** The PR reports a 17-byte file truncated to zero. The landed `FileCopyUtilsTests` asserts both count and content for the identical and `sub/../src` paths. A count of zero alone fits both the bug and its fix. The hard-link outcome is a prediction.

**Technical notes.** `spring-core`, `FileCopyUtils.java` and `FileCopyUtilsTests.java`. All four observations need temporary files because file identity and truncation happen when opening filesystem streams. The Challenge requires a local filesystem supporting hard links.

**Sources.** [FileCopyUtils.java](https://github.com/spring-projects/spring-framework/blob/797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1/spring-core/src/main/java/org/springframework/util/FileCopyUtils.java) · [FileCopyUtilsTests.java](https://github.com/spring-projects/spring-framework/blob/797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1/spring-core/src/test/java/org/springframework/util/FileCopyUtilsTests.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/797dd5bcd6d38e77cfdba3fbfcc884dd03b5efe1/spring-core/spring-core.gradle)

## FasterXML/jackson-databind#6479 · jackson-databind #6479 — Preserve the integer in a POJO node’s decimal readback

**Change and revisions.** Fix #6476: convert JDK integral `Number`s exactly in `POJONode` decimal accessors. Merged. Compare parent `b2ab08ea9d8021c2bee036951bbaae2b44402f59` with landed `66ade176743438d3b8247348465aa31eb95e24f7`. Submitted head `fff6f9adbe4b225a3669a42a8d098bbfe140f7b0`. Target tip `b2ab08ea9d8021c2bee036951bbaae2b44402f59`. [PR](https://github.com/FasterXML/jackson-databind/pull/6479) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/b2ab08ea9d8021c2bee036951bbaae2b44402f59...66ade176743438d3b8247348465aa31eb95e24f7)

**Public scenario.** Wrap an `AtomicLong` in `new POJONode(counter)` and call `asDecimal()`. Compare by numeric value with a decimal constructed from the written integer string. Hold the counter fixed during each call.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6479.1 · Intent | Set the counter to `9007199254740993` (2⁵³+1). | Before, `9007199254740992`. After, `9007199254740993`. | Binary64 cannot represent the odd integer between the two neighboring even numbers. Decimal and `long` both can. | The parent preserves the odd value or the merge rounds it. |
| FasterXML/jackson-databind#6479.2 · Variation | Change only the counter value to `9007199254740992` (2⁵³). | Both return exactly `9007199254740992`. | A power of two is exactly representable in binary64. | Either result differs numerically. |
| FasterXML/jackson-databind#6479.3 · Control | Wrap a custom `Number` whose `doubleValue()` is `2.5` and `longValue()` is `2`. | Both return `2.5`. | The fractional half is observable and exactly representable. | Either truncates the result to `2`. |
| FasterXML/jackson-databind#6479.4 · Challenge | At 2⁵³+1 read the same node via `asDecimal(BigDecimal.ZERO)` and `asDecimalOpt()`. | On the parent both give the rounded value from Intent, with a present optional. On the merge both give the exact odd value, also present. | A supported non-null number should produce the same value through all three accessors. | The default is returned, the optional is empty, or the decimal depends on the accessor. |

**Evidence and limits.** The PR’s historical `Long.MAX_VALUE` example and `POJONodeTest`’s atomic and adder examples locate the precision loss. Successful conversion or agreement between two rounded results misses the lost unit. The paired observations remain predictions.

**Technical notes.** Use the `tools.jackson.databind.node` API in the root Maven project. `POJONode.java` recognizes specific JDK integral types and leaves the fallback for an unknown `Number` in place. A live counter update would introduce an unrelated race.

**Sources.** [POJONode.java](https://github.com/FasterXML/jackson-databind/blob/66ade176743438d3b8247348465aa31eb95e24f7/src/main/java/tools/jackson/databind/node/POJONode.java) · [POJONodeTest.java](https://github.com/FasterXML/jackson-databind/blob/66ade176743438d3b8247348465aa31eb95e24f7/src/test/java/tools/jackson/databind/node/POJONodeTest.java) · [pom.xml](https://github.com/FasterXML/jackson-databind/blob/66ade176743438d3b8247348465aa31eb95e24f7/pom.xml) · [Issue #6476](https://github.com/FasterXML/jackson-databind/issues/6476)

## assertj/assertj#4280 · assertj #4280 — Apply recursive predicates to elements of an ordinary Iterable

**Change and revisions.** feat: support Iterable in usingRecursiveAssertion. Merged. Compare parent `74383c3c521fca354d3f2913d9e47b6b717f7a94` with landed `c7c7e93047ce934f3daf575f53a4ecb47d02946d`. Submitted head `82ce4a43e84626a191c9adab4eef9097fd72ba54`. Target tip `74383c3c521fca354d3f2913d9e47b6b717f7a94`. [PR](https://github.com/assertj/assertj/pull/4280) · [Immutable comparison](https://github.com/assertj/assertj/compare/74383c3c521fca354d3f2913d9e47b6b717f7a94...c7c7e93047ce934f3daf575f53a4ecb47d02946d)

**Public scenario.** Give a holder one `Iterable<String> items` field. Its value is a non-Collection, stateless iterator factory in a static nested class, with no instance fields exposing the elements to reflection. `iterator()` produces `good`, then `bad`. Use `assertThat(holder).usingRecursiveAssertion().allFieldsSatisfy(predicate)` with the default elements-only policy. Record strings passed to the predicate in encounter order and reject exactly `bad`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| assertj/assertj#4280.1 · Intent | Traverse `good`, then `bad`. | Parent passes without visiting either string. Merge visits `[good,bad]` and raises `AssertionError` identifying `items.[1]` (the second element). | The iterator exposes two elements, and the second alone violates the predicate. An indexed diagnostic must refer to that element. | The merge passes, visits a different sequence, or locates the failure at the first index. |
| assertj/assertj#4280.2 · Variation | Reverse only the iterator encounter order to `bad`, then `good`. | Parent still passes without those visits. Merge visits `[bad,good]` and reports the first index (`[0]`). | The predicate is unchanged. Reversal changes the location but preserves which value fails. | The original index is retained or the second callback never occurs. |
| assertj/assertj#4280.3 · Control | Use a `List.of("good", "bad")` as the field’s value. | Both visit the strings in that order and fail at index 1. | A `List` is a `Collection` on both revisions and defines iteration by position. | The values, reported index or failure differ between revisions. |
| assertj/assertj#4280.4 · Challenge | Keep the non-Collection iterator and reject the container by identity instead of rejecting either element. | Parent fails at `items`. Merge passes with the default elements-only policy. | The policy’s documented distinction between testing a container and testing its elements is observable even when every element passes. | The merge tests the container or the parent silently skips it. |
| assertj/assertj#4280.5 · Remaining defect | Use public reflection to load `RecursiveAssertionConfiguration$CollectionAssertionPolicy` in the recursive assertion package and look up `withCollectionAssertionPolicy` on `RecursiveAssertionAssert` and `RecursiveAssertionConfiguration.Builder` with that enum parameter. | Parent resolves the type and both public methods. Merge loses the old names, starting with `ClassNotFoundException` for the old enum. Existing code naming them requires migration. | Both the nested type and the methods are public on the parent. The merge renames them without forwarding aliases. | The old enum and signatures can all still be resolved from the merged core artifact. |

**Evidence and limits.** The PR describes an unchanged public signature, but the landed diff renames the policy enum and its configuration methods. `RecursiveAssertionDriver_IterablePolicyTest` records failure locations internally. Checking the public assertion, encounter order and original API names tests distinct consequences.

**Technical notes.** Use `assertj-core` with the public assertion receiver. `RecursiveAssertionDriver.java` assigns indices during its iterator loop. A wrapper storing a backing list in an ordinary field can let the parent reach that list by introspection and obscure the difference. The `assertj-core-tests` module contains the upstream fixtures.

**Sources.** [RecursiveAssertionAssert.java](https://github.com/assertj/assertj/blob/c7c7e93047ce934f3daf575f53a4ecb47d02946d/assertj-core/src/main/java/org/assertj/core/api/RecursiveAssertionAssert.java) · [RecursiveAssertionConfiguration.java](https://github.com/assertj/assertj/blob/c7c7e93047ce934f3daf575f53a4ecb47d02946d/assertj-core/src/main/java/org/assertj/core/api/recursive/assertion/RecursiveAssertionConfiguration.java) · [RecursiveAssertionDriver.java](https://github.com/assertj/assertj/blob/c7c7e93047ce934f3daf575f53a4ecb47d02946d/assertj-core/src/main/java/org/assertj/core/api/recursive/assertion/RecursiveAssertionDriver.java) · [RecursiveAssertionDriver_IterablePolicyTest.java](https://github.com/assertj/assertj/blob/c7c7e93047ce934f3daf575f53a4ecb47d02946d/assertj-tests/assertj-integration-tests/assertj-core-tests/src/test/java/org/assertj/tests/core/api/recursive/assertion/RecursiveAssertionDriver_IterablePolicyTest.java) · [pom.xml](https://github.com/assertj/assertj/blob/c7c7e93047ce934f3daf575f53a4ecb47d02946d/assertj-core/pom.xml) · [Issue #4269](https://github.com/assertj/assertj/issues/4269)

## apache/commons-codec#448 · commons-codec #448 — Compare a surname with input that cleans to the empty string

**Change and revisions.** [CODEC-347] Handle names emptied during Match Rating Approach cleaning. Merged. Compare parent `98eead1dcb3c469210f04832cfd309be46f680be` with landed `38087c0fc5233120a60c23de5318a4fb12ba648a`. Submitted head `36f838ef96a9237ac47e5800052ca4465a630b5d`. Target tip `98eead1dcb3c469210f04832cfd309be46f680be`. [PR](https://github.com/apache/commons-codec/pull/448) · [Immutable comparison](https://github.com/apache/commons-codec/compare/98eead1dcb3c469210f04832cfd309be46f680be...38087c0fc5233120a60c23de5318a4fb12ba648a)

**Public scenario.** Construct `MatchRatingApproachEncoder` and call `isEncodeEquals` with two strings. The public `encode(String)` method independently shows whether an input supplied any phonetic characters.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-codec#448.1 · Intent | Compare `"--"` with `"Smith"`. | Parent throws `StringIndexOutOfBoundsException`. Merge returns `false`. | Cleaning two hyphens leaves an empty string. The parent’s vowel step takes its first character. | The parent returns normally, or the merge throws or returns `true`. |
| apache/commons-codec#448.2 · Variation | Reverse only the positions of those two names. | Parent throws the same exception on the second cleaned name. Merge returns `false`. | An absence of phonetic content cannot become a match by exchanging the two arguments. | An exception survives on the merge or reversal changes the merged answer. |
| apache/commons-codec#448.3 · Control | Compare `"Smith"` with `"SMITH"`. | Both return `true`. | The MRA comparison accepts two equal names ignoring case after its trivial-input exclusions. | Either revision rejects this ordinary case. |
| apache/commons-codec#448.4 · Challenge | Compare `"--"` with `".,"` and independently read `encode` for each. | Both encoders return the empty string for both names. The comparison throws on the parent and returns `false` on the merge. | Two different spellings that both encode to nothing supply no positive match evidence. | The merged comparison returns `true` or fails despite both encodings being empty. |
| apache/commons-codec#448.5 · Remaining defect | Compare `"--"` with itself. Also read its encoding. | Both revisions are predicted to return `true` with an empty encoding. This leaves a discrepancy if the domain requires every name cleaned to empty to be unmatchable. | The raw case-insensitive equality shortcut still precedes cleaning. Ordinary raw empty-string comparisons already return `false`. | The merge returns `false` for the identical punctuation pair or its encoding is nonempty. |

**Evidence and limits.** The CODEC-347 regression asserts both argument positions and differently spelled cleaned-empty pairs. The PR scopes its fix to non-identical names. The identical-punctuation prediction exposes the remaining policy choice separately from that stated scope.

**Technical notes.** Use the root Commons Codec Maven module. `MatchRatingApproachEncoder.java` and `MatchRatingApproachEncoderTest.java` distinguish the initial equality check from the new cleaned-input guard. No file or dictionary is needed.

**Sources.** [MatchRatingApproachEncoder.java](https://github.com/apache/commons-codec/blob/38087c0fc5233120a60c23de5318a4fb12ba648a/src/main/java/org/apache/commons/codec/language/MatchRatingApproachEncoder.java) · [MatchRatingApproachEncoderTest.java](https://github.com/apache/commons-codec/blob/38087c0fc5233120a60c23de5318a4fb12ba648a/src/test/java/org/apache/commons/codec/language/MatchRatingApproachEncoderTest.java) · [pom.xml](https://github.com/apache/commons-codec/blob/38087c0fc5233120a60c23de5318a4fb12ba648a/pom.xml)

## jhy/jsoup#2610 · jsoup #2610 — Find a relative selector inside a following sibling’s subtree

**Change and revisions.** Improve :has() performance and correctness. Merged. Compare parent `922ee0113abc7c450819b07c3330b865d7961b84` with landed `da752cdcf8df5e960c8d51335263424147efdddd`. Submitted head `e0aab95149621992ce73e65cc7fcfc8d936751db`. Target tip `922ee0113abc7c450819b07c3330b865d7961b84`. [PR](https://github.com/jhy/jsoup/pull/2610) · [Immutable comparison](https://github.com/jhy/jsoup/compare/922ee0113abc7c450819b07c3330b865d7961b84...da752cdcf8df5e960c8d51335263424147efdddd)

**Public scenario.** Parse `<article id=a></article><div><span></span></div>` with `Jsoup.parse`. Call `doc.select("article:has(+ div span)")` and read the selected element IDs in document order. The `span` belongs to the adjacent `div`, outside `a`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| jhy/jsoup#2610.1 · Intent | Use the fixture in the stated sibling order. | Parent returns `[]`. Merge returns `[a]`. | `+ div` chooses the next element sibling of `a`. Its descendant `span` satisfies the rest of the relative selector. | The parent selects `a`, or the merge misses or duplicates it. |
| jhy/jsoup#2610.2 · Variation | Reverse only the two top-level elements. | Both return `[]`. | The only `div` is now a preceding sibling. | Either revision selects `a`. |
| jhy/jsoup#2610.3 · Control | On the original DOM remove only the descendant term from the query and select `article:has(+ div)`. | Both return `[a]`. | The adjacent sibling itself satisfies the existing simple relative selector. | The simple selector misses `a` on either revision. |
| jhy/jsoup#2610.4 · Challenge | Append another identical pair with anchor ID `b`. Select using `article:has(> missing, + div span)`, then reuse the query with its two alternatives exchanged. | Parent is predicted to return `[]` for both queries. Merge must return `[a,b]` for both in document order. | A disjunction gains no witness from `> missing`. The matching article precedes its own neighbor in each pair. Reversing selector alternatives cannot reorder results. | Either merged result loses a branch match, orders IDs differently, or emits a duplicate. |

**Evidence and limits.** `SelectorTest` includes an adjacent-sibling descendant, reversed selector alternatives, and false witnesses in preceding siblings. The old `StructuralEvaluator.Has` visits siblings and the target’s descendants without traversing each sibling subtree. A descendant entirely inside the article would miss the change. The brief makes no timing prediction.

**Technical notes.** Use the root jsoup Maven artifact. `QueryParser.java` and `HasEvaluator.java` select which branch and subtree to search. A parsed in-memory DOM supplies the complete fixture.

**Sources.** [HasEvaluator.java](https://github.com/jhy/jsoup/blob/da752cdcf8df5e960c8d51335263424147efdddd/src/main/java/org/jsoup/select/HasEvaluator.java) · [QueryParser.java](https://github.com/jhy/jsoup/blob/da752cdcf8df5e960c8d51335263424147efdddd/src/main/java/org/jsoup/select/QueryParser.java) · [StructuralEvaluator.java](https://github.com/jhy/jsoup/blob/da752cdcf8df5e960c8d51335263424147efdddd/src/main/java/org/jsoup/select/StructuralEvaluator.java) · [SelectorTest.java](https://github.com/jhy/jsoup/blob/da752cdcf8df5e960c8d51335263424147efdddd/src/test/java/org/jsoup/select/SelectorTest.java) · [pom.xml](https://github.com/jhy/jsoup/blob/da752cdcf8df5e960c8d51335263424147efdddd/pom.xml)

## FasterXML/jackson-core#1846 · jackson-core #1846 — Emit the allowed property name before its scalar value

**Change and revisions.** `FilteringParserDelegate` drops property name with `INCLUDE_NON_NULL`. Merged. Compare parent `2c6141a9916040d9013e0490d0d7859b63c11f76` with landed `7083c4c1f292bd285a083f493739ee3f4e42a006`. Submitted head `f6abe5a75cc525b460535d68411d1203336040c0`. Target tip `2c6141a9916040d9013e0490d0d7859b63c11f76`. [PR](https://github.com/FasterXML/jackson-core/pull/1846) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/2c6141a9916040d9013e0490d0d7859b63c11f76...7083c4c1f292bd285a083f493739ee3f4e42a006)

**Public scenario.** Use `JsonFactory` to read a JSON string and wrap the parser in `FilteringParserDelegate` with `Inclusion.INCLUDE_NON_NULL` and multiple matches allowed. Supply a `TokenFilter` whose `includeProperty(name)` returns `INCLUDE_ALL` for `b` and `null` otherwise. Read successive `nextToken()` results with their `currentName()` or `getIntValue()` payloads through end of input.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1846.1 · Intent | Read `{"a":1,"b":2}`. | Parent yields `[START_OBJECT, VALUE_NUMBER_INT(2), END_OBJECT]` then EOF. Merge yields `[START_OBJECT, PROPERTY_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT]` then EOF. | JSON requires a name for each object value. Filtering out `a` leaves exactly the `b` member. | The parent already emits `b`, or the merge loses or reorders any surviving token. |
| FasterXML/jackson-core#1846.2 · Variation | Reverse only input member order to `{"b":2,"a":1}`. | Both emit `[START_OBJECT, PROPERTY_NAME(b), VALUE_NUMBER_INT(2), END_OBJECT]` then EOF. | A first matching property uses the main token path on both pins. The projected object is the same. | Either stream contains `a`, omits `b`, or changes its position relative to `2`. |
| FasterXML/jackson-core#1846.3 · Control | For the original object use `INCLUDE_ALL_AND_PATH`. | Both produce the same four-token, named `b` projection and EOF. | This inclusion policy already preserves the path to a fully included value. | The parent or merge yields a bare integer. |
| FasterXML/jackson-core#1846.4 · Challenge | Copy the original-order filtered events in order to a real in-memory JSON generator and parse the output again. | Parent fails when asked to write `2` into the open object before a name. Merge closes successfully and reparses as one `b` property with integer `2`. | An independent JSON writer enforces object structure, and the reader checks the retained property’s value. | A valid parent result or an unwritable or differently populated merged object. |

**Evidence and limits.** The PR attributes the missing property name to the secondary token loop after an excluded sibling. `BasicParserFilteringTest` checks the exact merge tokens and a parser-to-writer copy. Comparing returned scalar values alone would accept the malformed parent stream.

**Technical notes.** Use the `tools.jackson.core` artifact and a string-backed parser. The EOF prediction is specific to that backend. `FilteringParserDelegate.java` changes the inclusion guard. The test’s `StrictNameMatchFilter` illustrates the public callback.

**Sources.** [FilteringParserDelegate.java](https://github.com/FasterXML/jackson-core/blob/7083c4c1f292bd285a083f493739ee3f4e42a006/src/main/java/tools/jackson/core/filter/FilteringParserDelegate.java) · [BasicParserFilteringTest.java](https://github.com/FasterXML/jackson-core/blob/7083c4c1f292bd285a083f493739ee3f4e42a006/src/test/java/tools/jackson/core/unittest/filter/BasicParserFilteringTest.java) · [pom.xml](https://github.com/FasterXML/jackson-core/blob/7083c4c1f292bd285a083f493739ee3f4e42a006/pom.xml)

## ben-manes/caffeine#1982 · caffeine #1982 — Enforce a weighted simulator budget above the signed-int limit

**Change and revisions.** track the camp and gd-wheel weighted size as a long. Merged. Compare parent `ca8d5a554f31312008fb69e6f2448dc5787ec575` with landed `a9454a0486cbd6e4949ff42eb2801e3b759b56fc`. Submitted head `72ef16742c1a8dd8a4f69d6d38dad10be486b1a5`. Target tip `3035438d7d702929938faf4941dd55f0946c24b0`. [PR](https://github.com/ben-manes/caffeine/pull/1982) · [Immutable comparison](https://github.com/ben-manes/caffeine/compare/ca8d5a554f31312008fb69e6f2448dc5787ec575...a9454a0486cbd6e4949ff42eb2801e3b759b56fc)

**Public scenario.** Create separate `CampPolicy` and `GDWheelPolicy` instances with `maximum-size=3000000000L`, using `ConfigFactory.parseMap(...).withFallback(ConfigFactory.load().getConfig("caffeine.simulator"))`. Record `AccessEvent.forKeyAndWeight(key,1000000000)` once per key. After each call read `stats().evictionCount()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| ben-manes/caffeine#1982.1 · Intent | Record keys `[0,1,2,3]`. | For both policies the parent cumulative counts are `[0,0,0,0]`. On the merge they are `[0,0,0,1]`. | Three entries exactly fill the budget. Admitting the fourth needs precisely one equal-weight eviction. A signed `int` wraps before the comparison. | Either series differs, including an eviction on the third access. |
| ben-manes/caffeine#1982.2 · Variation | Reverse only the key sequence to `[3,2,1,0]`, starting from empty policies. | Both policies give `[0,0,0,0]` before and `[0,0,0,1]` after in this encounter order too. | Four distinct keys with the same weights require the same eviction schedule in either direction. | The merge’s first eviction changes position or count when only key order changes. |
| ben-manes/caffeine#1982.3 · Control | Set the uniform weight to `100` with the same four keys and capacity. | Both policies and both revisions yield `[0,0,0,0]`. | Their total weight is 400, far below the budget. | An eviction occurs on this non-overflow trace. |
| ben-manes/caffeine#1982.4 · Challenge | From fresh policies, run the original four events then call public `finished()`. | Before, CAMP throws `IllegalStateException` when checking the resident sum and GD-Wheel returns normally despite zero evictions. On the merge both return normally after one eviction. | CAMP already summed resident weights in a long. The parent GD-Wheel sum and size both wrap together, so a passing self-check need not mean the budget held. | The reported shutdown behavior or the associated eviction counts differ. |
| ben-manes/caffeine#1982.5 · Remaining defect | On CAMP alone use capacity 3, insert keys `[0,1,2]` of weight 1, then hit key `2` with weight 3. Call `finished()`. | Both pins are predicted to evict only one older unit entry, leaving resident weight 4, and throw `IllegalStateException` on completion. | The hit moves key 2 to the back of its equal-cost queue. Increasing it by two requires eviction of both older unit entries. The hit path calls `evict()` only once. | CAMP finishes within the bound or the readback contradicts the predicted single eviction. |

**Evidence and limits.** `WeightedSizeOverflowTest` checks that both policies evict at least once. The PR reports CAMP’s shutdown failure and GD-Wheel’s silent over-retention. The exact counter sequence and small growing-hit trace are independent predictions.

**Technical notes.** These classes ship in the Caffeine `simulator` Gradle module. `CampPolicy.java` and `GDWheelPolicy.java` operate on integer event weights. No gigabyte allocation, trace file, or `Caffeine.newBuilder()` cache is involved.

**Sources.** [CampPolicy.java](https://github.com/ben-manes/caffeine/blob/a9454a0486cbd6e4949ff42eb2801e3b759b56fc/simulator/src/main/java/com/github/benmanes/caffeine/cache/simulator/policy/greedy_dual/CampPolicy.java) · [GDWheelPolicy.java](https://github.com/ben-manes/caffeine/blob/a9454a0486cbd6e4949ff42eb2801e3b759b56fc/simulator/src/main/java/com/github/benmanes/caffeine/cache/simulator/policy/greedy_dual/GDWheelPolicy.java) · [WeightedSizeOverflowTest.java](https://github.com/ben-manes/caffeine/blob/a9454a0486cbd6e4949ff42eb2801e3b759b56fc/simulator/src/test/java/com/github/benmanes/caffeine/cache/simulator/policy/greedy_dual/WeightedSizeOverflowTest.java) · [build.gradle.kts](https://github.com/ben-manes/caffeine/blob/a9454a0486cbd6e4949ff42eb2801e3b759b56fc/build.gradle.kts)

## vavr-io/vavr#3358 · vavr #3358 — Keep queue priority after comparator-based deduplication

**Change and revisions.** Preserve priority order in PriorityQueue.distinctBy. Merged. Compare parent `5c05d6b53a805d3c52c2832c78475b22b00b8cba` with landed `b4a639f209547a80834125a67274649392fcdb32`. Submitted head `902e3162a81e8c75eb2ffea774dbe96d64a1254e`. Target tip `5c05d6b53a805d3c52c2832c78475b22b00b8cba`. [PR](https://github.com/vavr-io/vavr/pull/3358) · [Immutable comparison](https://github.com/vavr-io/vavr/compare/5c05d6b53a805d3c52c2832c78475b22b00b8cba...b4a639f209547a80834125a67274649392fcdb32)

**Public scenario.** Build a Vavr `PriorityQueue<Integer>` containing `1,2,3,4` in natural priority order. Call `distinctBy(Comparator.comparingInt(i -> i % 2))`, then inspect `toList()` in dequeue order. The parity comparator defines ties for this operation. The queue already defines its priority.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| vavr-io/vavr#3358.1 · Intent | Deduplicate the natural-order queue by parity. | Parent yields `[2,1]`. Merge yields `[1,2]`. | Natural iteration first encounters odd `1` and even `2`. Sorting representatives by parity puts even first, while the original queue gives priority to the smaller integer. | Either the representatives or their dequeue order disagree. |
| vavr-io/vavr#3358.2 · Variation | Reverse only the original queue’s priority comparator. Insert the same four values in the same order and use the same parity comparator. | Both yield `[4,3]`. | Descending iteration chooses `4` and `3` as the first representatives. Both even-before-odd and descending priority order these representatives as 4,3. | Either returns a smaller duplicate or a different order. |
| vavr-io/vavr#3358.3 · Control | Use natural order for both queue priority and the deduplication comparator. | Both `toList()` results are `[1,2,3,4]`. | All four values belong to different equivalence classes in natural order. | Either loses an element or changes the priority sequence. |
| vavr-io/vavr#3358.4 · Challenge | Use a natural queue holding just `1`, apply `distinctBy(Comparator.reverseOrder())`, then `enqueue(2)` on the resulting queue. | Before, the new queue drains `[2,1]`. After, it drains `[1,2]`. The original singleton still drains `[1]`. | The singleton has no ordering ambiguity until a later insertion. The queue is persistent and its original priority governs future elements. | Either later order disagrees or enqueue mutates the original. |

**Evidence and limits.** `PriorityQueueTest` checks the natural-order parity example and a singleton followed by insertion. The PR reports both regressions failing before the change. Looking only at cardinality or set membership cannot reveal comparator replacement.

**Technical notes.** Use `io.vavr.collection.PriorityQueue` in the Maven `vavr` module. `PriorityQueue.java` feeds deduplicated iterator results into the new queue. The choice of comparator there affects both current and future dequeue order.

**Sources.** [PriorityQueue.java](https://github.com/vavr-io/vavr/blob/b4a639f209547a80834125a67274649392fcdb32/vavr/src/main/java/io/vavr/collection/PriorityQueue.java) · [PriorityQueueTest.java](https://github.com/vavr-io/vavr/blob/b4a639f209547a80834125a67274649392fcdb32/vavr/src/test/java/io/vavr/collection/PriorityQueueTest.java) · [pom.xml](https://github.com/vavr-io/vavr/blob/b4a639f209547a80834125a67274649392fcdb32/vavr/pom.xml) · [Issue #3357](https://github.com/vavr-io/vavr/issues/3357)

## qos-ch/logback#1072 · logback #1072 — Finish the stream before stopping the appender’s encoder

**Change and revisions.** fix: stop the encoder when an OutputStreamAppender is stopped. Merged. Compare parent `1c6f0bd528882cfb75e760116f3c5f5f0e277ae3` with landed `564e55695d01fe9aea9c14f28997f53e79f2c610`. Submitted head `ae4a7216d95b87b7f6167b8bd595ca4a14779e97`. Target tip `1c6f0bd528882cfb75e760116f3c5f5f0e277ae3`. [PR](https://github.com/qos-ch/logback/pull/1072) · [Immutable comparison](https://github.com/qos-ch/logback/compare/1c6f0bd528882cfb75e760116f3c5f5f0e277ae3...564e55695d01fe9aea9c14f28997f53e79f2c610)

**Public scenario.** Use `OutputStreamAppender<String>`, `ContextBase`, a recording byte-array stream and a started `EncoderBase<String>`. Its `headerBytes()`, `encode("x")` and `footerBytes()` return ASCII `H`, `X`, `F`. The footer is constant even after stop. Record footer generation, stream close and effective encoder-stop transitions. Start the appender, append `x`, then perform the two stops below, sampling both `isStarted()` flags after each.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| qos-ch/logback#1072.1 · Intent | Stop the appender first, then explicitly stop the encoder. | The appender stop emits `F` then closes on both. Before, its return leaves appender stopped and encoder started. The explicit stop releases it. After, appender stop itself releases the encoder following close, leaving both stopped at return. Final bytes are `HXF`. | A footer must still be writable before closing. An independent lifecycle read between the calls identifies the owner of cleanup. | Merged appender stop returns with an active encoder, stops it before close, or changes byte order. |
| qos-ch/logback#1072.2 · Variation | Reverse only the two stop calls: explicitly stop encoder first, then appender. | Both record effective encoder stop, footer, then stream close. The merged appender adds zero encoder-stop calls to an already stopped encoder. Both flags end false and bytes are `HXF`. | The encoder supplies its fixed footer even when inactive. Its prior public state makes the guard observable. | Either merged order differs or the appender calls the inactive encoder’s stop again. |
| qos-ch/logback#1072.3 · Control | After start and one append, inspect state before either stop. | Both expose emitted bytes `HX`, both flags true, and zero closes and encoder-stop calls. | Stopping semantics should not change ordinary event encoding or ownership while open. | A missing header/event or a premature stop or close. |
| qos-ch/logback#1072.4 · Challenge | After appender stop call appender stop again, without explicitly stopping the encoder. | Before, no encoder stop and one close in total. After, one encoder stop and one close in total. Both retain `HXF`. | Repeated stop on the stopped appender should not append a second footer or repeat cleanup. | The second stop changes the output or callback counts. |
| qos-ch/logback#1072.5 · Remaining defect | Make the stream throw `IOException` only when writing event byte `X`. Leave header/footer/close operational. Append once, then call `appender.stop()`. | Both are predicted to mark the appender stopped on the write error and return from stop with the stream still unclosed and encoder still started. | `subAppend` clears the started flag on I/O failure. The subsequent public stop checks that flag before performing either cleanup. | The merge releases both resources after this write failure. |
| qos-ch/logback#1072.6 · Remaining defect | Instead have `footerBytes()` throw an unchecked `IllegalStateException` while the encoder and appender are running. Invoke appender stop once. | On both pins the exception is predicted to escape, with the stream open and encoder and appender still started. | Footer generation precedes close and lifecycle transitions. The exception handling there covers `IOException` only. | The exception is handled or resource readbacks show successful cleanup. |

**Evidence and limits.** `OutputStreamAppenderEncoderLifeCycleTest` checks the two encoder states. The PR associates the old behavior with accumulated encoder resources on reconfiguration. The observation measures lifecycle ownership without a heap-growth benchmark. The two exceptional paths remain predictions.

**Technical notes.** Use the Maven `logback-core` module. Set a context on both objects, start the encoder, then set encoder and stream before starting the appender, as in the upstream fixture. `OutputStreamAppender.java` shows the lock, footer write, close and state transitions.

**Sources.** [OutputStreamAppender.java](https://github.com/qos-ch/logback/blob/564e55695d01fe9aea9c14f28997f53e79f2c610/logback-core/src/main/java/ch/qos/logback/core/OutputStreamAppender.java) · [OutputStreamAppenderEncoderLifeCycleTest.java](https://github.com/qos-ch/logback/blob/564e55695d01fe9aea9c14f28997f53e79f2c610/logback-core/src/test/java/ch/qos/logback/core/OutputStreamAppenderEncoderLifeCycleTest.java) · [pom.xml](https://github.com/qos-ch/logback/blob/564e55695d01fe9aea9c14f28997f53e79f2c610/logback-core/pom.xml) · [Issue #1073](https://github.com/qos-ch/logback/issues/1073)

## apache/commons-lang#1749 · commons-lang #1749 — Decode a sign-bit field as its unsigned magnitude

**Change and revisions.** Fix sign extension in BitField.getValue for top-bit fields. Merged. Compare parent `1a7ffb62400e6d7a666943de7f0c81d218ea7d0c` with landed `98dc24990bf93234cf63ed5c5dd43a4f07847baa`. Submitted head `6c75e5c10050a013fcecc3909b3f76ecd18b809a`. Target tip `89f5c4df4064536b4090a65b1127e317a3382e30`. [PR](https://github.com/apache/commons-lang/pull/1749) · [Immutable comparison](https://github.com/apache/commons-lang/compare/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c...98dc24990bf93234cf63ed5c5dd43a4f07847baa)

**Public scenario.** Construct `new BitField(0xFF000000)` using the `int` mask constructor. Call `getValue(int)` and compare with the magnitude of the top octet, independently computed by division of the unsigned holder by 2²⁴.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-lang#1749.1 · Intent | Use holder `0xFF123456`. | Before, `-1`. After, `255`. | The selected bit string is eight ones. Its magnitude is 255 independent of the other 24 bits. | Either answer differs from its predicted value. |
| apache/commons-lang#1749.2 · Variation | Change only the holder’s top bit from 1 to 0 (`0x7F123456`). | Both return `127`. | The seven surviving ones give 127, and the sign bit is clear. | Either returns a negative result or any value other than 127. |
| apache/commons-lang#1749.3 · Control | Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver. | Both return `255L`. | The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63. | The long overload disagrees with the unsigned octet value. |
| apache/commons-lang#1749.4 · Challenge | With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`. | Both produce holder `0xF000000000001234L`. The parent reads `-1L`. The merge reads `15L`. | Packing four ones cannot change the low bits. Extracting the selected nibble should undo the write. | A changed low suffix, a different packed holder, or an incorrect signed/unsigned readback. |

**Evidence and limits.** `BitFieldTest.testGetValueTopBit` supplies both holder widths and a setter round trip. Comparing only `getRawValue` never executes the shift responsible for sign extension. All predicted outputs are bit arithmetic, not measurements.

**Technical notes.** The root Commons Lang Maven artifact exposes `org.apache.commons.lang3.BitField`. Use `int` and `long` literals as shown to select the intended overload. The full-width signed representation is outside these narrow fields.

**Sources.** [BitField.java](https://github.com/apache/commons-lang/blob/98dc24990bf93234cf63ed5c5dd43a4f07847baa/src/main/java/org/apache/commons/lang3/BitField.java) · [BitFieldTest.java](https://github.com/apache/commons-lang/blob/98dc24990bf93234cf63ed5c5dd43a4f07847baa/src/test/java/org/apache/commons/lang3/BitFieldTest.java) · [pom.xml](https://github.com/apache/commons-lang/blob/98dc24990bf93234cf63ed5c5dd43a4f07847baa/pom.xml)

## junit-team/junit-framework#6046 · junit-framework #6046 — Expand output-directory placeholders in left-to-right order

**Change and revisions.** Expand output dir placeholders in a single pass. Merged. Compare parent `2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08` with landed `17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94`. Submitted head `8c7ac37f54214b1c326feaa50ba7a5f10e7de0ee`. Target tip `e3c0973468b1f683c8700afb490b3a869e75a771`. [PR](https://github.com/junit-team/junit-framework/pull/6046) · [Immutable comparison](https://github.com/junit-team/junit-framework/compare/2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08...17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94)

**Public scenario.** Use `LauncherDiscoveryRequestBuilder.request().configurationParameter(LauncherConstants.OUTPUT_DIR_PROPERTY_NAME, path).build().getOutputDirectoryCreator().getRootDirectory()`. Under a fresh temporary root pass the literal template `left-{uniqueNumber}/right-{uniqueNumber}-$literal`. For a reproducible order check make the default `SecureRandom` supply successive known longs `17,29` for the expansion, resetting the sequence between observations. Read the returned path and the directories that exist.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| junit-team/junit-framework#6046.1 · Intent | Use the two draws in the order `17,29`. | Both create and return `left-17/right-29-$literal` under the root. | The first path placeholder consumes the first draw. The second consumes the next. `$literal` belongs to the path. | Both draws appear but in different components, a literal changes, or the returned directory is missing. |
| junit-team/junit-framework#6046.2 · Variation | Reverse only the supplied draw sequence to `29,17`. | Both create and return `left-29/right-17-$literal`. | Independent left-to-right draws change labels when the input stream reverses. | Only one component changes, or the first draw reaches the second placeholder. |
| junit-team/junit-framework#6046.3 · Control | Use literal `left/right-$literal` with the same recording source. | Both create and return the exact path and consume zero draws for placeholder substitution. | There is no match for the placeholder pattern. | An expansion draw occurs or `$literal` is interpreted. |
| junit-team/junit-framework#6046.4 · Challenge | Within one built request ask the same creator for its root a second time. Read a marker file created under the first returned path through the second. | Both return the identical two-draw path on the second lookup, consume zero additional expansion draws, and see the marker bytes. | One request’s reporting root must remain usable by successive consumers. | A new root, new expansion, or missing marker on the repeated lookup. |
| junit-team/junit-framework#6046.5 · Remaining defect | Use two fresh discovery requests with the same one-placeholder template and deliberately repeat the first draw. Leave a marker file in the first returned directory. | Both are predicted to reuse the first directory and expose the old marker in the second. Independent random draws permit collisions despite the placeholder’s advertised uniqueness. | No exclusive reservation or collision retry appears in the creator. Reuse of an existing path is directly observable without waiting for a random collision. | The second request picks a distinct directory or refuses the collision. |

**Evidence and limits.** `OutputDirTests` validates the real filesystem path and checks two random values are unequal in its sample. Two draws can coincide. The refactor preserves independent expansion. `LauncherConstants` describes a unique number for each run. The collision observation tests whether a second request can reuse an existing root. No speedup for an application is claimed.

**Technical notes.** `junit-platform-launcher` creates the backing directory when its root is requested. All five observations need a temporary filesystem. For exact draw ordering use a test `SecureRandom` provider through the public Java security API, selected as default only for this isolated fixture, and restore it afterwards. Attribute consumption specifically to expansion. A discovery request without engine execution suffices. The default supplier in `LauncherDiscoveryRequestBuilder` delegates to `OutputDir`, and `HierarchicalOutputDirectoryCreator` remembers the first resolved root. `OutputDir.java` shows the random and path transformation.

**Sources.** [OutputDir.java](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/junit-platform-launcher/src/main/java/org/junit/platform/launcher/listeners/OutputDir.java) · [OutputDirTests.java](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/platform-tests/src/test/java/org/junit/platform/launcher/listeners/OutputDirTests.java) · [junit-platform-launcher.gradle.kts](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/junit-platform-launcher/junit-platform-launcher.gradle.kts) · [LauncherDiscoveryRequestBuilder.java](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/junit-platform-launcher/src/main/java/org/junit/platform/launcher/core/LauncherDiscoveryRequestBuilder.java) · [HierarchicalOutputDirectoryCreator.java](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/junit-platform-launcher/src/main/java/org/junit/platform/launcher/core/HierarchicalOutputDirectoryCreator.java) · [LauncherConstants.java](https://github.com/junit-team/junit-framework/blob/17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/junit-platform-launcher/src/main/java/org/junit/platform/launcher/LauncherConstants.java)

## qos-ch/logback#1077 · logback #1077 — Recognize literal punctuation and capture the archive index

**Change and revisions.** Escape regex metacharacters of literal text in FileNamePattern regexes. Merged. Compare parent `c74b5f592959c2df6740b3a3cf1c951f561d02b3` with landed `a82d3fa6e3a928a81bf01e0639c45feb362a203a`. Submitted head `05595f7f1ac209dded4bf688cc58dfef3871cf5c`. Target tip `c74b5f592959c2df6740b3a3cf1c951f561d02b3`. [PR](https://github.com/qos-ch/logback/pull/1077) · [Immutable comparison](https://github.com/qos-ch/logback/compare/c74b5f592959c2df6740b3a3cf1c951f561d02b3...a82d3fa6e3a928a81bf01e0639c45feb362a203a)

**Public scenario.** Construct `new FileNamePattern("app.(%i).log", new ContextBase())`, call `toRegexForFixedDate(Instant.EPOCH)`, compile with `Pattern.compile`, then use `Matcher.matches()` against the entire basename. Read group 1 only after a match.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| qos-ch/logback#1077.1 · Intent | Match `app.(7).log`. | Before, no match. After, a match with exactly one capture whose value is `7`. | The two parentheses are literal filename characters. Only `%i` contributes a numeric capture. | The parent matches it or the merge rejects it, changes the capture number, or returns punctuation in the captured index. |
| qos-ch/logback#1077.2 · Variation | Change only the candidate basename to `app.7.log`. | Before, a match with group 1 equal to `7`. After, no match. | Unescaped parentheses become regex grouping, consuming no characters in the old pattern. Literal parentheses must consume both. | The merged regex accepts the filename missing both parentheses. |
| qos-ch/logback#1077.3 · Control | Use `app-%i-log` and candidate `app-7-log`. | Both match with one capture containing `7`. | The literal hyphens have no regex meaning outside a character class. | Either rejects the filename or shifts the numeric capture. |
| qos-ch/logback#1077.4 · Challenge | Use `dir(x/foo+[%d{yyyy.MM.dd,UTC}].(%i).txt` and instant `2003-05-20T12:00:00Z`. Render index 7 with `convertMultipleArguments(instant,7)`, then compile both `toRegex()` and the fixed-date regex and match the rendered filename. | Before, compiling the unbalanced directory parenthesis fails with `PatternSyntaxException`. After, both full patterns match `dir(x/foo+[2003.05.20].(7).txt`, and the fixed-date capture is `7`. | The renderer supplies a real producible path. Matching it tests the separate generic, fixed-date and formatting APIs together. | A merged regex cannot compile, fails to match that rendering, or gives a wrong fixed-date counter. |
| qos-ch/logback#1077.5 · Remaining defect | Put the plus inside the date format instead: pattern `r-%d{yyyy+MM,UTC}-%i`, same instant and index 7. Compare generic and fixed-date regexes against the rendered `r-2003+05-7`. | The generic regex is predicted to miss the real name on both pins. The fixed-date regex should miss it on the parent but match and capture `7` on the merge. | Generic `toRegex()` delegates the whole date to its own formatter. The new fixed-date branch escapes the already formatted string. A plus used as a date separator must survive literally. | The generic merged regex also matches the rendered plus-separated name, or the fixed-date readback differs. |

**Evidence and limits.** `FileNamePatternTest` checks metacharacters and the capture. The linked issues report failures during appender startup, archive cleanup and restart. The public regex and formatter reveal the naming error without rolling or overwriting files. The date-format-plus case extends beyond the merged regression.

**Technical notes.** Use Maven `logback-core`, `FileNamePattern.java` and `FileNamePatternTest.java`. Pin UTC for the date fixture. `DateTokenConverter` handles generic date-pattern conversion separately from fixed-date formatting. `CharSequenceToRegexMapper` passes a lone plus through as regex syntax, while explicitly quoting a literal dot.

**Sources.** [FileNamePattern.java](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/src/main/java/ch/qos/logback/core/rolling/helper/FileNamePattern.java) · [FileNamePatternTest.java](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/src/test/java/ch/qos/logback/core/rolling/helper/FileNamePatternTest.java) · [pom.xml](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/pom.xml) · [CharSequenceToRegexMapper.java](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/src/main/java/ch/qos/logback/core/util/CharSequenceToRegexMapper.java) · [DateTokenConverter.java](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/src/main/java/ch/qos/logback/core/rolling/helper/DateTokenConverter.java) · [Issue #914](https://github.com/qos-ch/logback/issues/914) · [Issue #933](https://github.com/qos-ch/logback/issues/933)

## junit-team/junit-framework#5852 · junit-framework #5852 — Keep CSV quoting within each annotation value

**Change and revisions.** Parse CsvSource.value[] elements  separately. Merged. Compare parent `4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f` with landed `9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441`. Submitted head `9065921382d080c2e93545c2fc8153f0402687da`. Target tip `0032fe8325d374f1bcc7fc52a04be3dd6a2d2d8e`. [PR](https://github.com/junit-team/junit-framework/pull/5852) · [Immutable comparison](https://github.com/junit-team/junit-framework/compare/4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f...9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441)

**Public scenario.** Use a Jupiter `@ParameterizedTest` whose sole parameter is `ArgumentsAccessor`. Record `size()` and every `getString(i)` in order for each invocation. Execute just this method with an in-process public Platform `Launcher` request and Jupiter’s engine, with parallel execution disabled. `@CsvSource` uses its default comma delimiter and single-quote quoting. In the expectations, `\n` denotes one LF.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| junit-team/junit-framework#5852.1 · Intent | Supply `@CsvSource({"a, 'b", "c', d"})`. | Parent invokes once with `[a, b\nc, d]` (three fields). Merge invokes twice with `[a,b]`, then `[c',d]`. | The parent joins the source strings with LF. A parser reset between documents ends the unterminated quote after `b`. The quote after unquoted `c` is literal. | The merge combines invocations, drops a field, changes its text, or reports a different order. |
| junit-team/junit-framework#5852.2 · Variation | Reverse only the two `value[]` elements. | Both invoke twice, first `[c',d]`, then `[a,b]`. | The trailing unmatched opening quote is now at the end of the aggregate input as well as at the end of its own document. | Either revision produces a cross-record newline or changes row order. |
| junit-team/junit-framework#5852.3 · Control | Use two balanced values `"a, 'b'"` and `"c, d"`. | Both invoke twice with `[a,b]`, then `[c,d]`. | A closed quote ends before the boundary under either scope rule. | Rows combine, reorder or retain quote delimiters. |
| junit-team/junit-framework#5852.4 · Challenge | Place the original character sequence in a single `value[]` element `"a, 'b\nc', d"`. | Both invoke once with `[a, b\nc, d]`. | Here the newline is inside one quoted field in one document. No annotation-element boundary interrupts it. | The merge splits at LF inside a single quoted value, rejects it, or loses a column. |

**Evidence and limits.** The PR describes the FastCSV behavior change from v5 to v6. `CsvArgumentsProviderTests` asserts two exact rows on the merge and multiple records in one element. Merely counting successful tests, or binding two arguments while ignoring a third, would conceal the parent’s field shape.

**Technical notes.** Use `junit-jupiter-params`, the matching Jupiter engine and Platform launcher from each Gradle revision. `jupiter-tests` holds the upstream provider test. `CsvArgumentsProvider.java` is package-private. The public launcher invocation exercises annotation discovery, argument aggregation and delivery in memory. No child JVM or external CSV file is needed.

**Sources.** [CsvArgumentsProvider.java](https://github.com/junit-team/junit-framework/blob/9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441/junit-jupiter-params/src/main/java/org/junit/jupiter/params/provider/CsvArgumentsProvider.java) · [CsvSource.java](https://github.com/junit-team/junit-framework/blob/9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441/junit-jupiter-params/src/main/java/org/junit/jupiter/params/provider/CsvSource.java) · [CsvArgumentsProviderTests.java](https://github.com/junit-team/junit-framework/blob/9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441/jupiter-tests/src/test/java/org/junit/jupiter/params/provider/CsvArgumentsProviderTests.java) · [junit-jupiter-params.gradle.kts](https://github.com/junit-team/junit-framework/blob/9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441/junit-jupiter-params/junit-jupiter-params.gradle.kts)

## FasterXML/jackson-databind#6427 · jackson-databind #6427 — Pass one array, with its elements in order, to a delegating varargs creator

**Change and revisions.** Fix #6426: call varargs creators with fixed arity. Merged. Compare parent `7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb` with landed `d26cb644d4d9f914106462f77952e7d3e0af041c`. Submitted head `af0f0d7e15f413eaa6102014433800d3d00c9108`. Target tip `7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb`. [PR](https://github.com/FasterXML/jackson-databind/pull/6427) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/7a28c809d8ba6472b08a18e65c7a2fb5c2ca13bb...d26cb644d4d9f914106462f77952e7d3e0af041c)

**Public scenario.** Use a Jackson 3 mapper and a public class whose sole creator is a public constructor annotated `@JsonCreator(mode = DELEGATING)` taking `Object... args`. Store that array in a field. Call `readValue` on a two-element JSON array and inspect the field's length, each element's runtime type and its value.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6427.1 · Intent | Read `["a",1]` as the class above. | Before, expect one argument whose value is an array containing string "a" then integer 1. After, expect two arguments, the string followed by the integer. | Java varargs can receive an existing array as a single fixed-arity argument. Its length and indexed elements identify whether another array was wrapped around it. | The landed field has length one, contains a nested array, or changes a type, value or position. |
| FasterXML/jackson-databind#6427.2 · Variation | Reverse only the JSON element order to `[1,"a"]`. | Before, expect the same extra layer with integer then string inside. After, the two top-level arguments must be integer 1 then string "a". | A JSON array preserves positions even when the constructor uses varargs. | Either revision normalizes the order, or only one landed ordering has the right depth. |
| FasterXML/jackson-databind#6427.3 · Control | Use a properties-based creator with two named parameters, integer id and trailing string varargs; read `{"id":7,"args":["a","b"]}`. | Both return id 7 and exactly the sequence ["a","b"]. | Property names identify the two constructor arguments and the JSON array gives the second argument its order. | An exception, lost id or nested/reordered strings on either pin. |
| FasterXML/jackson-databind#6427.4 · Challenge | Keep the delegating mode, use an annotated public static factory accepting `String...`, and read `[]`. Inspect the array supplied to the factory. | Before, expect a mapping failure adapting the array to a single String. After, the factory receives a non-null zero-length array. | A typed delegate both exposes an erroneous cast and distinguishes no elements from one null element. | The old factory receives an empty array or the landed one fails or receives a different shape. |

**Evidence and limits.** The PR reports both the typed failure and the silent Object-array nesting. `DelegatingVarargsCreator6426Test` covers delegating constructors, factories and unaffected multi-argument paths. Merely obtaining a non-null instance misses an extra array level. The predictions use the arguments retained by the created object.

**Technical notes.** Use the root jackson-databind Maven module, its matching jackson-core and Jackson annotations. The selected branch adapts MethodHandles in `UnreflectHandleSupplier`; newer branch layouts mentioned in the PR place the fix elsewhere.

**Sources.** [UnreflectHandleSupplier.java](https://github.com/FasterXML/jackson-databind/blob/d26cb644d4d9f914106462f77952e7d3e0af041c/src/main/java/tools/jackson/databind/util/internal/UnreflectHandleSupplier.java) · [DelegatingVarargsCreator6426Test.java](https://github.com/FasterXML/jackson-databind/blob/d26cb644d4d9f914106462f77952e7d3e0af041c/src/test/java/tools/jackson/databind/deser/creators/DelegatingVarargsCreator6426Test.java) · [pom.xml](https://github.com/FasterXML/jackson-databind/blob/d26cb644d4d9f914106462f77952e7d3e0af041c/pom.xml)

## ben-manes/caffeine#1990 · caffeine #1990 — Keep console output writable after printing a simulator report

**Change and revisions.** flush the console report writer instead of closing System.out. Merged. Compare parent `37b9bd971a122eb36f0dcd13c80deb263df1f935` with landed `b1a39030476a7667bc1b78de687d901686d93618`. Submitted head `a082f5dabb610e9b038a022f27c1fed1fa555ea5`. Target tip `37b9bd971a122eb36f0dcd13c80deb263df1f935`. [PR](https://github.com/ben-manes/caffeine/pull/1990) · [Immutable comparison](https://github.com/ben-manes/caffeine/compare/37b9bd971a122eb36f0dcd13c80deb263df1f935...b1a39030476a7667bc1b78de687d901686d93618)

**Public scenario.** Save System.out and install a UTF-8 PrintStream over a close-recording byte sink. Use new TableReporter(ConfigFactory.load().getConfig("caffeine.simulator"), Set.of()) and one PolicyStats("test") with one recorded hit and one miss. Use the same stats throughout. Call its public print(List.of(stats)), write and flush the marker [done] through the same PrintStream, and record bytes, close count and error flag. Restore the original stream in finally.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| ben-manes/caffeine#1990.1 · Intent | Print the report, then write the marker. | Before, expect report bytes only, one close and an error on the later write. After, expect the identical report, an additional platform line separator, then [done], zero closes and a clear error flag. | The process supplies the console and retains the right to append bytes after the report. | The landed reporter swallows the marker, changes its position or closes the stream. |
| ben-manes/caffeine#1990.2 · Variation | Reverse only the order of the report and marker writes, retaining the same marker flush. | Both sinks contain [done] followed by the report. Before, the reporter then closes the stream once. After, it adds a line separator and stays open. | The marker precedes any possible close in this ordering. | A missing or displaced leading marker, or a landed close. |
| ben-manes/caffeine#1990.3 · Control | Capture the first report with the same fixture and no later writer. | Both produce the same headers and test row, in the same column order. Compare those records independently of the final separator. | Changing stream ownership should preserve the visible report columns and data. | Different rendered data, missing headers or a truncated first report. |
| ben-manes/caffeine#1990.4 · Challenge | Call print(List.of(stats)) twice on the same reporter, emitting no marker between calls. | Before, expect just the first report. After, expect two adjacent complete copies in call order and no close. | Each report should equal the single-report control. | Only the first copy is visible after the fix, or the second differs from the first. |

**Evidence and limits.** The PR names the later simulator timing line as lost output. Its second submitted commit explicitly adds println before flush, which accounts for the extra separator. TextReporterTest records stream closure. The first report can render successfully on both revisions, so it alone cannot establish continued ownership.

**Technical notes.** Use the Gradle simulator module and its console reporter configuration. All four observations replace JVM-global stdout, require exclusive use and restore it even on failure. A synchronous in-memory sink suffices.

**Sources.** [TextReporter.java](https://github.com/ben-manes/caffeine/blob/b1a39030476a7667bc1b78de687d901686d93618/simulator/src/main/java/com/github/benmanes/caffeine/cache/simulator/report/TextReporter.java) · [TextReporterTest.java](https://github.com/ben-manes/caffeine/blob/b1a39030476a7667bc1b78de687d901686d93618/simulator/src/test/java/com/github/benmanes/caffeine/cache/simulator/report/TextReporterTest.java) · [build.gradle.kts](https://github.com/ben-manes/caffeine/blob/b1a39030476a7667bc1b78de687d901686d93618/build.gradle.kts) · [TableReporter.java](https://github.com/ben-manes/caffeine/blob/b1a39030476a7667bc1b78de687d901686d93618/simulator/src/main/java/com/github/benmanes/caffeine/cache/simulator/report/table/TableReporter.java)

## assertj/assertj#4423 · assertj #4423 — Preserve URI fragment assertions through the move into AbstractUriAssert

**Change and revisions.** Move URI assertion implementations to `AbstractUriAssert`. Merged. Compare parent `01230a16a2812f8596974c09b4fee9a128c556c0` with landed `ef7ca9655ec8200a072cc4bc2f81a1e1944927f3`. Submitted head `3cc8c278c4c9256904195355d7e9a68ceaabd6b4`. Target tip `01230a16a2812f8596974c09b4fee9a128c556c0`. [PR](https://github.com/assertj/assertj/pull/4423) · [Immutable comparison](https://github.com/assertj/assertj/compare/01230a16a2812f8596974c09b4fee9a128c556c0...ef7ca9655ec8200a072cc4bc2f81a1e1944927f3)

**Public scenario.** Obtain an assertion with `Assertions.assertThat(URI.create("https://example.org/p#part"))`. Exercise the public fluent fragment methods, record whether the receiver itself is returned, and catch the first AssertionError. Identify the failing assertion by which call threw.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| assertj/assertj#4423.1 · Intent | Call hasFragment("part") followed by hasNoFragment() on the returned receiver. | Both pins return the same receiver from the first call, then throw AssertionError on the second. | The JDK URI reports fragment "part"; successful fluent assertions continue with the same object. | The positive check throws, the fluent chain loses its receiver or the absence check passes. |
| assertj/assertj#4423.2 · Variation | Reverse only the order of those two assertions on a fresh equivalent receiver. | Both throw on hasNoFragment() first. The positive assertion is never reached. | Sequential assertion chains stop on their first failure. | The second call executes, the first succeeds or either revision throws a different exception type. |
| assertj/assertj#4423.3 · Control | Use the same URI without the #part suffix and call hasNoFragment(). | Both return the same assertion object. | URI.getFragment() is null for an omitted fragment. | The assertion fails or returns a different receiver. |
| assertj/assertj#4423.4 · Challenge | Hold the decoded fragment fixed and encode its p as %70. Call hasFragment("part") and hasFragment("%70art") independently. | Both accept "part" and reject "%70art" with AssertionError. | URI.getFragment() decodes escaped octets, while getRawFragment() exposes the spelling. | The raw spelling is accepted, or only one pin accepts the decoded spelling. |

**Evidence and limits.** The PR relocates URI checks and their tests. UriAssert_hasFragment_Test and UriAssert_hasNoFragment_Test illustrate the public contract. Calling an internal helper would miss a broken fluent bridge. Percent encoding and call order are independent extensions.

**Technical notes.** Use Maven's assertj-core module, java.net.URI and the public AssertJ entry point. Scope is fragment behavior within the larger URI refactor.

**Sources.** [AbstractUriAssert.java](https://github.com/assertj/assertj/blob/ef7ca9655ec8200a072cc4bc2f81a1e1944927f3/assertj-core/src/main/java/org/assertj/core/api/AbstractUriAssert.java) · [UriAssert_hasFragment_Test.java](https://github.com/assertj/assertj/blob/ef7ca9655ec8200a072cc4bc2f81a1e1944927f3/assertj-tests/assertj-integration-tests/assertj-core-tests/src/test/java/org/assertj/tests/core/api/uri/UriAssert_hasFragment_Test.java) · [UriAssert_hasNoFragment_Test.java](https://github.com/assertj/assertj/blob/ef7ca9655ec8200a072cc4bc2f81a1e1944927f3/assertj-tests/assertj-integration-tests/assertj-core-tests/src/test/java/org/assertj/tests/core/api/uri/UriAssert_hasNoFragment_Test.java) · [pom.xml](https://github.com/assertj/assertj/blob/ef7ca9655ec8200a072cc4bc2f81a1e1944927f3/assertj-core/pom.xml)

## jhy/jsoup#2567 · jsoup #2567 — Clone a node at each selected DOM insertion point

**Change and revisions.** Add Elements.before(Node) and after/prepend/append(Node) #953. Merged. Compare parent `3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94` with landed `25abf40684f598f93b1fdbb7ca80a99bf8107c94`. Submitted head `965283d310bb4a3adb037ea8adf27715664a85c9`. Target tip `3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94`. [PR](https://github.com/jhy/jsoup/pull/2567) · [Immutable comparison](https://github.com/jhy/jsoup/compare/3c6e73f0fdede3679a05e41b4cb55a35b3c3ae94...25abf40684f598f93b1fdbb7ca80a99bf8107c94)

**Public scenario.** Parse `<main><p id=a></p><p id=b></p></main><aside><i>x</i></aside>`. Select both p elements and retain the attached i node from aside. Apply Elements.before(Node) and inspect main's child list by index, the node identities, both parent links and the source in aside. Record overload availability on each revision.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| jhy/jsoup#2567.1 · Intent | Call before(source) on the two paragraphs. | Before, the Node overload is absent on Elements. After, main has [i(x),p#a,i(x),p#b]; the i nodes are distinct clones and the original remains under aside. | A DOM node has one parent. One reference cannot remain under aside and occupy both sibling positions. | The merge moves the original, duplicates at only one position, changes order or shares a clone. |
| jhy/jsoup#2567.2 · Variation | Reverse only the relative insertion direction, using after(source) on the same selection in a fresh document. | Before, this overload is also absent. After, the order is [p#a,i(x),p#b,i(x)] with the same ownership and distinctness. | The insertion direction fixes which side of each target receives its new sibling. | A clone appears before either target or parentage differs from the first observation. |
| jhy/jsoup#2567.3 · Control | Use the established before(String) overload with "<i>x</i>" on both paragraphs. | Both produce [i(x),p#a,i(x),p#b] and leave the aside child untouched. | Markup insertion is a rendered-content control for this literal element. | Either revision produces a different sibling sequence. |
| jhy/jsoup#2567.4 · Challenge | Change the first clone’s text to y. Verify the second clone and original by identity and child text. | Before, the Node overload is absent. After, texts in observation order [first clone,second clone,original] are [y,x,x] and all three keep their post-insertion parents. | Independent deep copies preserve child ownership as well as top-level element identity. | Mutating one clone changes another text or detaches another node. |

**Evidence and limits.** Issue #953 describes the former outerHtml workaround. ElementsTest adds Node-overload cases. Equal serialization alone cannot establish source ownership or independence of the inserted subtrees.

**Technical notes.** Use jsoup’s Maven root, the HTML parser and org.jsoup.select.Elements. Reflection can distinguish an absent overload on the parent from an exception inside an overload that exists.

**Sources.** [Elements.java](https://github.com/jhy/jsoup/blob/25abf40684f598f93b1fdbb7ca80a99bf8107c94/src/main/java/org/jsoup/select/Elements.java) · [ElementsTest.java](https://github.com/jhy/jsoup/blob/25abf40684f598f93b1fdbb7ca80a99bf8107c94/src/test/java/org/jsoup/select/ElementsTest.java) · [pom.xml](https://github.com/jhy/jsoup/blob/25abf40684f598f93b1fdbb7ca80a99bf8107c94/pom.xml) · [Issue #953](https://github.com/jhy/jsoup/issues/953)

## apache/commons-lang#1729 · commons-lang #1729 — Retain supplementary decimal digits in their encounter order

**Change and revisions.** Fix StringUtils.getDigits dropping supplementary digits. Merged. Compare parent `ae9c787a68a7a97aead7d2d7e02e78aed56922c9` with landed `7e29cde71c6c1673c2dd1d7f88f58416582d7158`. Submitted head `f7f523984d5d1a4be43b55f4085af86f4c5bc7fe`. Target tip `4c6abb128d952e7369fae8a18656bed9338d293c`. [PR](https://github.com/apache/commons-lang/pull/1729) · [Immutable comparison](https://github.com/apache/commons-lang/compare/ae9c787a68a7a97aead7d2d7e02e78aed56922c9...7e29cde71c6c1673c2dd1d7f88f58416582d7158)

**Public scenario.** Construct D from `Character.toChars(0x1D7CF)`. Pass a String to StringUtils.getDigits and read the result as Unicode code points, including its UTF-16 length.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-lang#1729.1 · Intent | Use the input "a" + D + "9". | Before, expect [U+0039] of length 1. After, expect [U+1D7CF,U+0039] of UTF-16 length 3. | D is one decimal digit encoded in two UTF-16 code units. Filtering preserves the full digit and encounter order. | The landed output loses a surrogate, substitutes ASCII 1 or emits the wrong order. |
| apache/commons-lang#1729.2 · Variation | Reverse only the order of the two digit tokens, using "a9" + D. | Before, still [U+0039]. After, [U+0039,U+1D7CF], again of UTF-16 length 3. | The retention predicate stays identical and only the matching positions change. | The merge sorts the digits or drops D in this position. |
| apache/commons-lang#1729.3 · Control | Pass "a" followed by Devanagari digit U+0967 and ASCII 9. | Both return [U+0967,U+0039]. | Both code points are decimal digits in the BMP, each represented by a single char. | Either disappears or is normalized to a different digit. |
| apache/commons-lang#1729.4 · Challenge | Insert a stray high surrogate separated from D by x immediately before D in the main input. | Before, expect only ASCII 9. After, expect precisely [U+1D7CF,U+0039] with no isolated surrogate. | A standalone surrogate is not a decimal digit and cannot consume the following valid pair. | A stray surrogate survives or the adjacent valid digit is skipped. |

**Evidence and limits.** The PR reports loss of the supplementary digit and adds a regression in StringUtilsTest. A count or a check for ASCII 9 cannot distinguish normalization from retention of the actual code point.

**Technical notes.** Use the commons-lang3 Maven root. The oracle is the JDK code-point digit predicate on a JDK recognizing U+1D7CF as a decimal digit.

**Sources.** [StringUtils.java](https://github.com/apache/commons-lang/blob/7e29cde71c6c1673c2dd1d7f88f58416582d7158/src/main/java/org/apache/commons/lang3/StringUtils.java) · [StringUtilsTest.java](https://github.com/apache/commons-lang/blob/7e29cde71c6c1673c2dd1d7f88f58416582d7158/src/test/java/org/apache/commons/lang3/StringUtilsTest.java) · [pom.xml](https://github.com/apache/commons-lang/blob/7e29cde71c6c1673c2dd1d7f88f58416582d7158/pom.xml)

## spring-projects/spring-framework#37586 · spring-framework #37586 — Reject saturation at the first out-of-range double-to-long boundary

**Change and revisions.** Detect overflow for floating-point numbers in `NumberUtils`. Merged. Compare parent `e52815a5cbb01bc9f3a585f1425644091f38d820` with landed `a13ae0678b35b4d676f47ce3b05c0acae8b38163`. Submitted head `afc046f2a912314fc97be869814e442d5f3e84f0`. Target tip `62c0f6f59e6be8cd4f20046cceceb5b31f56f63c`. [PR](https://github.com/spring-projects/spring-framework/pull/37586) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/e52815a5cbb01bc9f3a585f1425644091f38d820...a13ae0678b35b4d676f47ce3b05c0acae8b38163)

**Public scenario.** Call `NumberUtils.convertNumberToTargetClass(x, Long.class)` with a boxed Double. Read the returned long exactly or record the thrown type. Construct the boundary with hexadecimal binary floating-point literals, avoiding decimal parsing differences.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37586.1 · Intent | Use x = 0x1.0p63, exactly +2^63. | Before, expect Long.MAX_VALUE. After, expect IllegalArgumentException. | The largest signed long is 2^63 − 1. Narrowing via Double.longValue() saturates at that limit. | The positive boundary returns a Long on the merge or raises no overflow signal. |
| spring-projects/spring-framework#37586.2 · Variation | Change only the sign, x = -0x1.0p63. | Both return Long.MIN_VALUE exactly. | The signed range includes its negative endpoint. Rejection at both endpoints would lose one legal value. | The merge rejects or rounds the negative endpoint. |
| spring-projects/spring-framework#37586.3 · Control | Use -1.75 with the same target. | Both return Long(-1). | In-range conversion truncates towards zero. | Either returns -2, a different type or an exception. |
| spring-projects/spring-framework#37586.4 · Challenge | At public DefaultConversionService.convert, hold the source 1.0e20 fixed and target BigInteger.class. | Before, expect BigInteger.valueOf(Long.MAX_VALUE). After, expect the integer 100000000000000000000. | 10^20 lies beyond signed long yet is exactly representable as this double and has an integral BigInteger representation. | The service clips the result on the merge, throws for this finite input or drops decimal places. |

**Evidence and limits.** The PR reports both saturation and the conversion-service case. NumberUtilsTests covers range handling. Asserting that a conversion merely succeeds would lose the large integer silently.

**Technical notes.** Use Gradle spring-core. The direct NumberUtils call exposes its own exception type. The service adds conversion exception wrapping on failing inputs. Pin the target class on every observation.

**Sources.** [NumberUtils.java](https://github.com/spring-projects/spring-framework/blob/a13ae0678b35b4d676f47ce3b05c0acae8b38163/spring-core/src/main/java/org/springframework/util/NumberUtils.java) · [NumberUtilsTests.java](https://github.com/spring-projects/spring-framework/blob/a13ae0678b35b4d676f47ce3b05c0acae8b38163/spring-core/src/test/java/org/springframework/util/NumberUtilsTests.java) · [spring-core.gradle](https://github.com/spring-projects/spring-framework/blob/a13ae0678b35b4d676f47ce3b05c0acae8b38163/spring-core/spring-core.gradle) · [NumberToNumberConverterFactory.java](https://github.com/spring-projects/spring-framework/blob/a13ae0678b35b4d676f47ce3b05c0acae8b38163/spring-core/src/main/java/org/springframework/core/convert/support/NumberToNumberConverterFactory.java)

## junit-team/junit-framework#6180 · junit-framework #6180 — Restore all three JVM locale defaults after a Jupiter test

**Change and revisions.** `@DefaultLocale` restores locale for each category. Merged. Compare parent `07663f0ccae40bfed632b42470c7a8456d62df30` with landed `df9857ddc678e459e9220c19779ed1ac3c76013b`. Submitted head `cdcd2591985e2d101ed0a38578cc918b3a6dd6dd`. Target tip `07663f0ccae40bfed632b42470c7a8456d62df30`. [PR](https://github.com/junit-team/junit-framework/pull/6180) · [Immutable comparison](https://github.com/junit-team/junit-framework/compare/07663f0ccae40bfed632b42470c7a8456d62df30...df9857ddc678e459e9220c19779ed1ac3c76013b)

**Public scenario.** In an exclusive in-process Jupiter launch, save the ordinary, DISPLAY and FORMAT defaults. Establish the baseline by calling Locale.setDefault(US), setDefault(DISPLAY,FRANCE), then setDefault(FORMAT,JAPAN). Execute a public test fixture annotated @DefaultLocale("de-DE") through the JUnit Platform launcher. Sample the three locales in the test and immediately after execute returns. Always restore the three original defaults in that order, ordinary default first.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| junit-team/junit-framework#6180.1 · Intent | Use the baseline-setting order described above. | Both should expose German defaults during the test. Before, expect [US,US,US] afterward; after, [US,FRANCE,JAPAN] in ordinary/DISPLAY/FORMAT order. | Setting an ordinary default overwrites both categories, whereas category-specific setters can make the three defaults differ. | The merge loses either category or leaves the annotated locale installed. |
| junit-team/junit-framework#6180.2 · Variation | Reverse only the order of setDefault(US) and setDefault(DISPLAY,FRANCE), keeping the FORMAT call last. | Both still see German defaults inside. Before, [US,US,US] afterward. After, [US,US,JAPAN], exactly the baseline at launch. | The later ordinary setter supersedes the earlier DISPLAY setter; FORMAT remains distinct. | The fix restores FRANCE here or loses JAPAN. |
| junit-team/junit-framework#6180.3 · Control | Start with all defaults US and apply the same annotation. | Both see the annotated locale during the test and all US afterward. | When all defaults coincide, saving the ordinary default suffices. | A category diverges after an otherwise successful test. |
| junit-team/junit-framework#6180.4 · Challenge | Keep the original three distinct defaults, but make the annotated test fail intentionally after recording all three. Observe the launcher summary and process state. | Both report a failed test. Before, cleanup leaves [US,US,US]. After, cleanup restores [US,FRANCE,JAPAN]. | Teardown must restore shared process state even after a test assertion fails. | The failure disappears or any landed locale leaks after execute returns. |

**Evidence and limits.** DefaultLocaleTests and the release note describe restoration after @DefaultLocale. Reading only Locale.getDefault() after execution passes even when both categorical defaults were lost.

**Technical notes.** Use the matching Jupiter engine, test fixtures and Platform launcher. All four observations require the Jupiter lifecycle and exclusive access to JVM-wide locale state; disable parallel execution and use a finally block. A second process is unnecessary.

**Sources.** [DefaultLocaleExtension.java](https://github.com/junit-team/junit-framework/blob/df9857ddc678e459e9220c19779ed1ac3c76013b/junit-jupiter-api/src/main/java/org/junit/jupiter/api/util/DefaultLocaleExtension.java) · [DefaultLocaleTests.java](https://github.com/junit-team/junit-framework/blob/df9857ddc678e459e9220c19779ed1ac3c76013b/jupiter-tests/src/test/java/org/junit/jupiter/api/util/DefaultLocaleTests.java) · [junit-jupiter-api.gradle.kts](https://github.com/junit-team/junit-framework/blob/df9857ddc678e459e9220c19779ed1ac3c76013b/junit-jupiter-api/junit-jupiter-api.gradle.kts) · [DefaultLocale.java](https://github.com/junit-team/junit-framework/blob/df9857ddc678e459e9220c19779ed1ac3c76013b/junit-jupiter-api/src/main/java/org/junit/jupiter/api/util/DefaultLocale.java)

## FasterXML/jackson-core#1838 · jackson-core #1838 — Honor the configured quote convention when writing a pre-serialized string

**Change and revisions.** Escape custom quote char in `SerializableString` name and value writes. Merged. Compare parent `d5111cba1d2869cd1add583da3ddee1c83617d0c` with landed `2d37cb842e1dd2d02c76b8ed2f2266874891d1fb`. Submitted head `e04e4c0e8287742a622c1d3a9cf160a30fbc0ae2`. Target tip `d5111cba1d2869cd1add583da3ddee1c83617d0c`. [PR](https://github.com/FasterXML/jackson-core/pull/1838) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/d5111cba1d2869cd1add583da3ddee1c83617d0c...2d37cb842e1dd2d02c76b8ed2f2266874891d1fb)

**Public scenario.** Use Jackson 3 JsonFactory with a single-quote delimiter and a generator over StringWriter. For the benign scalar `green`, supply a recording SerializableString that delegates every method and return value to a normal SerializedString. Record whether the generator obtains raw text or asks the caller for an already quoted representation. Compare final output with writeString("green") from the same factory.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1838.1 · Intent | Write the recording value once, then close the generator. | Both produce the single-quoted scalar green. Before, the generator requests the quoted character representation; after, it obtains getValue() and does not request pre-quoted data. | The public SerializableString API offers raw and pre-quoted forms. Only the generator knows which delimiter this factory selected. | The merge uses the pre-quoted form for this custom delimiter or differs from its String overload. |
| FasterXML/jackson-core#1838.2 · Variation | Change only the factory delimiter to the ordinary double quote. | Both emit the ordinary double-quoted scalar and use the pre-quoted character path. | The cached representation is designed for the ordinary JSON convention. | The ordinary writer loses the fast path or either output differs from the String overload. |
| FasterXML/jackson-core#1838.3 · Control | Keep the custom delimiter and write the ordinary Java String overload without the recording wrapper. | Both emit the same five letters enclosed in the configured delimiters. | The value contains no characters needing escapes and supplies an independent byte-for-character oracle. | Letters, delimiters or resulting length differ. |
| FasterXML/jackson-core#1838.4 · Challenge | Keep the same benign text and custom delimiter. In a ByteArrayOutputStream generator, write an object with separate recording wrappers for the name green and value green. Compare to both ordinary String overloads and decode as UTF-8. | Before, expect both wrappers to receive pre-quoted UTF-8 requests. After, both supply getValue() with no pre-quoted request. On both, decoded output equals the equivalent ordinary String name/value object, in that order. | A byte destination selects the shipped UTF8JsonGenerator instead of WriterBasedJsonGenerator; both public slots use the factory delimiter. | Only one slot honors the raw-text route after the fix, the field/value pair changes, or the encoded object differs from its ordinary-string control. |

**Evidence and limits.** The landed CustomQuoteCharTest covers both generator backends. A simple-output equality test on these benign values would miss the change in which representation the caller supplies. Callback choice is a source prediction for these implementations.

**Technical notes.** Use the 3.1 jackson-core Maven module and ObjectWriteContext.empty(). Keep the recording implementation transparent and the buffers small enough to accept the short value in one append. All outputs are local memory.

**Sources.** [UTF8JsonGenerator.java](https://github.com/FasterXML/jackson-core/blob/2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/src/main/java/tools/jackson/core/json/UTF8JsonGenerator.java) · [WriterBasedJsonGenerator.java](https://github.com/FasterXML/jackson-core/blob/2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/src/main/java/tools/jackson/core/json/WriterBasedJsonGenerator.java) · [CustomQuoteCharTest.java](https://github.com/FasterXML/jackson-core/blob/2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/src/test/java/tools/jackson/core/unittest/json/CustomQuoteCharTest.java) · [pom.xml](https://github.com/FasterXML/jackson-core/blob/2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/pom.xml) · [SerializableString.java](https://github.com/FasterXML/jackson-core/blob/2d37cb842e1dd2d02c76b8ed2f2266874891d1fb/src/main/java/tools/jackson/core/SerializableString.java)

## google/gson#3144 · gson #3144 — Preserve the legal relative URI whose spelling is null

**Change and revisions.** Fix URI and URL adapters deserializing the string "null" as null. Merged. Compare parent `b8bc58254c4bc1c3ef93372c547ccc42b948dd56` with landed `6c06cbc679fc088fbc36117c9e45244b6b1fe9c4`. Submitted head `29f7eecc6ddc54bd767be7b53a983579a30d01ac`. Target tip `e2292f9c9f2e07a4791827e8eea34aa7d80545d6`. [PR](https://github.com/google/gson/pull/3144) · [Immutable comparison](https://github.com/google/gson/compare/b8bc58254c4bc1c3ef93372c547ccc42b948dd56...6c06cbc679fc088fbc36117c9e45244b6b1fe9c4)

**Public scenario.** Use a new Gson and call fromJson on a JSON document with target java.net.URI.class. Inspect object nullness, URI.isAbsolute() and URI.toString(). Keep actual JSON null distinct from the quoted four-character string.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| google/gson#3144.1 · Intent | Deserialize the JSON string "null" (including the JSON quotation marks). | Before, expect Java null. After, expect a non-null relative URI whose toString() is null spelled with four letters. | new URI("null") is a legal relative reference and serializes as text. | The merge returns null, raises an exception or changes the URI text. |
| google/gson#3144.2 · Variation | Change only JSON token kind from that string to bare null. | Both return Java null. | JSON null denotes absence. It has a different token kind from a four-letter JSON string. | The bare token becomes a URI on either revision. |
| google/gson#3144.3 · Control | Deserialize the JSON string "other" as URI. | Both return a non-null relative URI whose text is other. | The JDK accepts that relative path and it has no special sentinel spelling. | A null value or a change to the spelling. |
| google/gson#3144.4 · Challenge | Keep the JSON string "null" but select URL.class, which requires an absolute URL with a protocol. | Before, expect Java null. After, expect JsonSyntaxException for the invalid URL and no return value. | The JDK URL syntax requires a protocol here, independently of Gson’s valid relative-URI behavior. | The merge silently returns null or accepts it as a URL. |

**Evidence and limits.** The PR reports the URI round-trip loss and the hidden URL syntax error. DefaultTypeAdaptersTest exercises both adapters. Checking only the unquoted null token cannot reveal either change.

**Technical notes.** Use the gson Maven module and the stock URI and URL adapters. Constructing these objects needs no URL connection, resolver or server.

**Sources.** [TypeAdapters.java](https://github.com/google/gson/blob/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4/gson/src/main/java/com/google/gson/internal/bind/TypeAdapters.java) · [DefaultTypeAdaptersTest.java](https://github.com/google/gson/blob/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4/gson/src/test/java/com/google/gson/functional/DefaultTypeAdaptersTest.java) · [pom.xml](https://github.com/google/gson/blob/6c06cbc679fc088fbc36117c9e45244b6b1fe9c4/gson/pom.xml)

## apache/commons-collections#702 · commons-collections #702 — Keep insertion-ordered property views consistent after null remapping

**Change and revisions.** Remove stale keys in OrderedProperties compute and merge. Merged. Compare parent `4db4327796f9679b9e57f6788d1d7bb2e8459360` with landed `751a9868cb995423355ffe2d76c90109df20a7bf`. Submitted head `a92af41b8e1ada5a81e3fc6c9988a769be903eda`. Target tip `4db4327796f9679b9e57f6788d1d7bb2e8459360`. [PR](https://github.com/apache/commons-collections/pull/702) · [Immutable comparison](https://github.com/apache/commons-collections/compare/4db4327796f9679b9e57f6788d1d7bb2e8459360...751a9868cb995423355ffe2d76c90109df20a7bf)

**Public scenario.** Create OrderedProperties, insert a first, b second, and compute a with a remapper returning null. Inspect the operation's return, get("a"), size(), and Collections.list(keys()). Reinsert a and observe its position again.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-collections#702.1 · Intent | Start with [a,b]. Remove a by null computation, then put("a","new"). | Both remove the mapping and return null. Before, predict enumeration [a,b] immediately after removal and [a,b] after reinsertion. After, expect [b], then [b,a]. | A removed and reinserted key is a new insertion after all surviving entries. | The landed enumeration ever contains a missing mapping or places the new a first. |
| apache/commons-collections#702.2 · Variation | Reverse only the original insertion order to [b,a]. | Before, predict stale [b,a] after removal and [b,a] after reinsertion. After, [b] then [b,a]. | Even when final ordering coincides, intermediate enumeration must match live mappings. | The landed intermediate enumeration contains a or a survivor disappears. |
| apache/commons-collections#702.3 · Control | Start with [a,b] and compute a non-null replacement on a. | Both return the replacement and retain [a,b], with a mapped to the returned value. | Replacing a present value does not create a new key position. | A key moves, disappears or retains its old value. |
| apache/commons-collections#702.4 · Challenge | Start with [a,b], remove a using merge("a","x",(old,x) -> null) and call toString() and list(keys()). | Both remove the backing mapping. Before, the PR reports NullPointerException in toString() and predicts [a,b] from keys(). After, expect a printable single mapping b and [b]. | A map with a single live non-null property must be printable without consulting a removed key. | The merged string mentions a or throws, or enumeration differs from [b]. |
| apache/commons-collections#702.5 · Remaining defect | From [a,b], instead remove a with computeIfPresent("a",(k,v) -> null). Read get, size and enumeration immediately. | Predict both revisions return null and size one yet enumerate [a,b], leaving the same stale key through a different Map operation. | The inherited computeIfPresent removes a mapping; the ordered enumeration should contain [b]. | Enumeration is [b] on the merge and agrees with the live mapping throughout. |
| apache/commons-collections#702.6 · Remaining defect | Start from [a,b] and call keySet().remove("a"). Read get("a"), size() and enumeration. | Predict both revisions report removal from the key set and enumerate [b], but get("a") still returns its original value and size stays two. | A backed Map key view must remove the corresponding mapping. This class returns its orderedKeys set directly. | The landed map actually loses a and every view agrees with size one. |
| apache/commons-collections#702.7 · Remaining defect | From [a,b], take entrySet(), remove its entry for a via the iterator, then obtain a fresh entrySet(). | Predict both return a fresh view that still contains a followed by b, with get("a") still present. | Map.entrySet() is backed by the map; this implementation materializes a separate LinkedHashSet of entries. | The landed iterator removal deletes the live mapping and the fresh view shows [b]. |
| apache/commons-collections#702.8 · Remaining defect | From [a,b], call putAll with a LinkedHashMap whose only entry is c mapped to null. Catch the null-value rejection and read keys() and get("c"). | On both, predict NullPointerException, no mapping for c, yet enumeration [a,b,c]. | No Properties mapping can hold null. A failed single-entry insertion must not expose a key whose mapping never existed. | On the merge c is absent from both enumeration and backing map after the exception. |

**Evidence and limits.** The PR reports the compute/merge inconsistency and names toString as a consumer. OrderedPropertiesTest exercises their null results. An assertion on size() alone cannot detect a stale ordered key. The neighboring computeIfPresent prediction requires separate observation.

**Technical notes.** Use the Maven commons-collections4 root and the insertion-order contract of OrderedProperties. Compare enumeration snapshots as lists after every mutation.

**Sources.** [OrderedProperties.java](https://github.com/apache/commons-collections/blob/751a9868cb995423355ffe2d76c90109df20a7bf/src/main/java/org/apache/commons/collections4/properties/OrderedProperties.java) · [OrderedPropertiesTest.java](https://github.com/apache/commons-collections/blob/751a9868cb995423355ffe2d76c90109df20a7bf/src/test/java/org/apache/commons/collections4/properties/OrderedPropertiesTest.java) · [pom.xml](https://github.com/apache/commons-collections/blob/751a9868cb995423355ffe2d76c90109df20a7bf/pom.xml)

## vavr-io/vavr#3353 · vavr #3353 — Consume a one-shot slice once when searching for its last occurrence

**Change and revisions.** Read the slice once in lastIndexOfSlice. Merged. Compare parent `607177756008736c272fc42bd371c0761eb3ab07` with landed `6d4ac13c448599ebfe36512a4cae7c00c6f861fe`. Submitted head `60e82350dc1812e90fccbb6d1cdafa7c014db387`. Target tip `607177756008736c272fc42bd371c0761eb3ab07`. [PR](https://github.com/vavr-io/vavr/pull/3353) · [Immutable comparison](https://github.com/vavr-io/vavr/compare/607177756008736c272fc42bd371c0761eb3ab07...6d4ac13c448599ebfe36512a4cae7c00c6f861fe)

**Public scenario.** Use Vavr Vector.of(1,2,3,1,2). Pass an Iterable<Integer> backed by a fresh Java stream's iterator method; have a wrapper count calls to iterator(). Invoke lastIndexOfSlice once and retain the count or thrown exception. Recreate the one-shot input for each observation.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| vavr-io/vavr#3353.1 · Intent | Search for [1,2] in the vector. | Before, expect IllegalStateException on acquiring a second iterator. After, one acquisition and index 3. | Candidate starts for [1,2] are 0 and 3; a last-index search must return 3. | The merge traverses twice, throws or returns the earlier index. |
| vavr-io/vavr#3353.2 · Variation | Reverse only the slice element order to [2,1]. | Before, expect the same second-acquisition failure. After, one acquisition and −1. | The fixed vector contains no adjacent pair [2,1]. | A reordered match is invented or only the no-match path still acquires twice. |
| vavr-io/vavr#3353.3 · Control | Use the ordinary repeatable Vavr List.of(1,2) as slice. | Both return 3. | Repeatability changes the acquisition constraint but preserves the slice contents. | A different index on either revision. |
| vavr-io/vavr#3353.4 · Challenge | Use a linear Vavr List receiver with the same five elements and call lastIndexOfSliceOption with a fresh one-shot [1,2]. | Before, expect the same acquisition failure. After, expect Some(3) and exactly one acquisition. | A linear representation and an Option return type do not change the ordered last match. | The alternate receiver returns None, changes position or reacquires the slice. |

**Evidence and limits.** The PR gives the failing stream-supplier call and reports the new AbstractSeqTest on several sequence types. An ordinary List input hides the defect because it tolerates repeated acquisition.

**Technical notes.** Use the vavr Maven module with the shipped indexed and linear implementations. Keep java.util.stream.Stream distinct from io.vavr.collection.Stream when constructing the one-shot fixture.

**Sources.** [IndexedSeq.java](https://github.com/vavr-io/vavr/blob/6d4ac13c448599ebfe36512a4cae7c00c6f861fe/vavr/src/main/java/io/vavr/collection/IndexedSeq.java) · [AbstractSeqTest.java](https://github.com/vavr-io/vavr/blob/6d4ac13c448599ebfe36512a4cae7c00c6f861fe/vavr/src/test/java/io/vavr/collection/AbstractSeqTest.java) · [pom.xml](https://github.com/vavr-io/vavr/blob/6d4ac13c448599ebfe36512a4cae7c00c6f861fe/vavr/pom.xml)

## qos-ch/logback#1051 · logback #1051 — Schedule AM/PM rollover at civil noon and midnight

**Change and revisions.** Support HALF_DAY periodicity for AM/PM date patterns. Merged. Compare parent `42d75d76bebc4789edcd06869e8ad6f5b74c8da4` with landed `ddc7459d0022d4c07b2800490f6e607258d1f567`. Submitted head `3c7d2ea2697677f96b36fa13f000c0096958b6be`. Target tip `94ba1a07acb6ebfa15043c1bbf701b4c3a634616`. [PR](https://github.com/qos-ch/logback/pull/1051) · [Immutable comparison](https://github.com/qos-ch/logback/compare/42d75d76bebc4789edcd06869e8ad6f5b74c8da4...ddc7459d0022d4c07b2800490f6e607258d1f567)

**Public scenario.** Construct RollingCalendar("yyyy-MM-dd-a", UTC, Locale.US). Inspect getPeriodicityType() and getNextTriggeringDate(instant). Use Instants with explicit UTC offsets; compare the next boundary as an exact instant.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| qos-ch/logback#1051.1 · Intent | Start at 2026-01-02T11:59:59Z. | Before, expect TOP_OF_DAY and January 3 00:00Z. After, expect HALF_DAY and January 2 12:00Z. | The formatted AM/PM token changes at noon before the date changes. | A landed trigger skips noon, fires early or has the wrong periodicity. |
| qos-ch/logback#1051.2 · Variation | Change only the start instant to 2026-01-02T12:00:00Z, exactly on the boundary. | Before, expect TOP_OF_DAY and January 3 00:00Z. After, HALF_DAY and January 3 00:00Z. | The next change after noon is midnight, not noon again. | The returned boundary is at or before the input, or after midnight. |
| qos-ch/logback#1051.3 · Control | Use pattern yyyy-MM-dd with the original morning instant. | Both select TOP_OF_DAY and January 3 00:00Z. | A date-only pattern has no noon distinction. | Either pin promotes a date-only pattern to half-day. |
| qos-ch/logback#1051.4 · Challenge | Use the AM/PM pattern. Call periodBarriersCrossed on January 2 00:00Z to January 3 12:00Z and independently enumerate the successive triggers. | Before, expect one daily barrier. After, expect three in order: January 2 noon, January 3 midnight, January 3 noon. The public count must be three. | The interval spans 36 hours in UTC and includes exactly these format changes. | The count differs from the three enumerated boundaries or any trigger moves. |
| qos-ch/logback#1051.5 · Remaining defect | Use America/New_York, the same AM/PM pattern, and 2026-03-08T05:00Z, local midnight on the spring-forward day. Read the next trigger in local time. | Before, expect next local midnight. After, predict 13:00 EDT (17:00Z), one hour late for local noon (16:00Z). | Civil noon is when the AM/PM marker changes. Adding twelve elapsed hours to this local midnight crosses a one-hour clock advance. | The merge returns the actual local noon, 16:00Z. |
| qos-ch/logback#1051.6 · Remaining defect | At 2026-01-02T00:00Z, call getEndOfNextNthPeriod(start, 1_073_741_824) with the AM/PM pattern. | Before, expect a future date under daily periodicity. After, predict the exact input midnight again. | HALF_DAY multiplies the int period count by 12 before adding hours. For this count that product is three times 2^32, which wraps to zero. A positive future period cannot end at the input. | The merge returns a strictly later instant consistent with the requested half-days. |

**Evidence and limits.** Issue #976 reports daily rollover with the AM/PM pattern. RollingCalendarTest covers detection, boundaries and collisions. Matching only the enum leaves the computed time untested. The daylight-saving prediction goes beyond the reported UTC examples.

**Technical notes.** The public RollingCalendar in logback-core exposes the trigger used by rolling policy, so no appender, log file or wall-clock wait is needed. Use JDK time-zone rules for America/New_York on the named date.

**Sources.** [PeriodicityType.java](https://github.com/qos-ch/logback/blob/ddc7459d0022d4c07b2800490f6e607258d1f567/logback-core/src/main/java/ch/qos/logback/core/rolling/helper/PeriodicityType.java) · [RollingCalendar.java](https://github.com/qos-ch/logback/blob/ddc7459d0022d4c07b2800490f6e607258d1f567/logback-core/src/main/java/ch/qos/logback/core/rolling/helper/RollingCalendar.java) · [RollingCalendarTest.java](https://github.com/qos-ch/logback/blob/ddc7459d0022d4c07b2800490f6e607258d1f567/logback-core/src/test/java/ch/qos/logback/core/rolling/helper/RollingCalendarTest.java) · [pom.xml](https://github.com/qos-ch/logback/blob/ddc7459d0022d4c07b2800490f6e607258d1f567/logback-core/pom.xml) · [Issue #976](https://github.com/qos-ch/logback/issues/976)

## jhy/jsoup#2630 · jsoup #2630 — Apply HTML foreign-name adjustments inside SVG and MathML

**Change and revisions.** Add the foreign name casing rules. Merged. Compare parent `093e2f58492c531667e551e8793513a41b22443e` with landed `37aea49902972cec9a53dc2c65023729f1c3715b`. Submitted head `886223f735e01c599f9a2e960447b58332f8e5b0`. Target tip `093e2f58492c531667e551e8793513a41b22443e`. [PR](https://github.com/jhy/jsoup/pull/2630) · [Immutable comparison](https://github.com/jhy/jsoup/compare/093e2f58492c531667e551e8793513a41b22443e...37aea49902972cec9a53dc2c65023729f1c3715b)

**Public scenario.** Parse an HTML string containing `<svg><lineargradient viewbox='1'></lineargradient><radialgradient></radialgradient></svg>`. Get the two element children by DOM index. Read their exact tagName() spellings and iterate the first child's actual attribute keys, avoiding case-insensitive lookup.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| jhy/jsoup#2630.1 · Intent | Parse the two SVG child elements in the stated order. | Before, expect [lineargradient,radialgradient] and key viewbox. After, expect [linearGradient,radialGradient] and key viewBox on the first child. | The HTML parser’s SVG tag-name and attribute adjustment tables specify these spellings. DOM child order follows source order. | Names are merely found by a case-insensitive selector, remain lowercase or occupy the wrong positions. |
| jhy/jsoup#2630.2 · Variation | Reverse only the two complete sibling elements, leaving the attribute on lineargradient. | Before, [radialgradient,lineargradient], key viewbox on the second child. After, [radialGradient,linearGradient], key viewBox on the second. | Sibling reordering must not change which element owns the attribute or which foreign table applies. | The slot changes but the key remains on the first node, or casing changes with position. |
| jhy/jsoup#2630.3 · Control | Use an HTML div instead of the SVG containing element, keeping the child source spelling and attributes. | Both preserve lower-case HTML names and key viewbox. | The adjustment rules are namespace-specific. | Foreign-name casing leaks into HTML. |
| jhy/jsoup#2630.4 · Challenge | Parse a MathML math element with an mi child bearing the lower-case definitionurl attribute. Read the stored key, serialize, then reparse with the HTML parser. | Before, expect definitionurl on both reads. After, expect definitionURL on both, with identical value. | The MathML attribute adjustment table has this explicit spelling and serialized output must preserve the DOM meaning across a second parse. | The key is lowercase on the merge or the serialized form reparses differently. |

**Evidence and limits.** HtmlParserTest and PositionTest cover foreign content. A non-null attribute read alone may succeed under case-insensitive lookup. Inspect exact stored names and child positions. The WHATWG tables cited by the PR are the independent spelling oracle.

**Technical notes.** Use jsoup’s root Maven module and its default HTML parser. The XML parser uses a different contract. In the MathML observation use a simple unique attribute value such as 'u'.

**Sources.** [ForeignNames.java](https://github.com/jhy/jsoup/blob/37aea49902972cec9a53dc2c65023729f1c3715b/src/main/java/org/jsoup/parser/ForeignNames.java) · [HtmlParserTest.java](https://github.com/jhy/jsoup/blob/37aea49902972cec9a53dc2c65023729f1c3715b/src/test/java/org/jsoup/parser/HtmlParserTest.java) · [PositionTest.java](https://github.com/jhy/jsoup/blob/37aea49902972cec9a53dc2c65023729f1c3715b/src/test/java/org/jsoup/parser/PositionTest.java) · [pom.xml](https://github.com/jhy/jsoup/blob/37aea49902972cec9a53dc2c65023729f1c3715b/pom.xml)

## FasterXML/jackson-databind#6454 · jackson-databind #6454 — Emit an empty array when the singleton’s only value is suppressed

**Change and revisions.** Fix #6299: do not unwrap single-element container whose only element is filtered out. Merged. Compare parent `e47547ce754ca3f2bb2d588e72f93ead778038e6` with landed `b63b8749041d31159c24d46018559bdcc23dc3a9`. Submitted head `cbadc05a45bd114e1d4f150266171e657268f767`. Target tip `e47547ce754ca3f2bb2d588e72f93ead778038e6`. [PR](https://github.com/FasterXML/jackson-databind/pull/6454) · [Immutable comparison](https://github.com/FasterXML/jackson-databind/compare/e47547ce754ca3f2bb2d588e72f93ead778038e6...b63b8749041d31159c24d46018559bdcc23dc3a9)

**Public scenario.** Use JsonMapper.builder() with APPLY_JSON_INCLUDE_FOR_CONTAINERS and WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED enabled. A bean has a=1 and v, an ArrayList<String> containing one empty string, annotated with @JsonInclude(content=NON_EMPTY). Use a Jackson property-order mix-in to specify the exact field order. Write the bean to a String and read the complete token sequence with a fresh parser through end of input.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-databind#6454.1 · Intent | Request property order [a,v]. | Before, the issue reports a property name v with no value and the reader rejects the document. After, expect an object with numeric a=1 followed by v=[], closing object, then end of input. | Filtering removes all candidate values. The PR retains the container and the JSON grammar requires each emitted name to have one value. | The merge omits v, emits null, leaves malformed output or changes property order. |
| FasterXML/jackson-databind#6454.2 · Variation | Reverse only the requested property order to [v,a]. | Before, the issue reports a write error on the next property because v lacks a value. After, expect v=[], then numeric a=1, closing object and end of input. | A complete empty array satisfies the outstanding value before the next name, whichever property runs first. | The write still fails after the merge or completes with a different sequence. |
| FasterXML/jackson-databind#6454.3 · Control | Keep the first property order and set v to a singleton containing "x". | Both serialize a=1 followed by v as the scalar string x. | One retained element is eligible for singleton unwrapping. | The kept singleton is lost or unnecessarily wrapped. |
| FasterXML/jackson-databind#6454.4 · Challenge | Use v=["x",""] with the first property order, then parse the output independently. | Both serialize a=1 followed by an array v with sole element x. | Unwrapping is determined from an original singleton. A two-element input remains an array even when one value is filtered. | v becomes a scalar, both inputs survive, or input ends before the array/object closing tokens. |
| FasterXML/jackson-databind#6454.5 · Remaining defect | Replace the inclusion filter with a contentFilter whose equals("x") throws an identifiable exception. Give v one x, specify value inclusion ALWAYS and inspect the public mapping exception path. | Before, predict the path identifies v and element index 0. After, predict failure while checking emptiness carries the property but loses index 0. | Indexed container serialization ordinarily identifies the element causing a failure. The PR notes the new preliminary check propagates the filter error without the element-index wrapper. | The landed diagnostic still retains index 0 for this early failure, or the old path already lacks that index. |
| FasterXML/jackson-databind#6454.6 · Remaining defect | Keep both flags and content NON_EMPTY. Serialize v declared Iterable<String>, backed by an Iterable whose iterator() always returns the same iterator initially holding just x. Make v the last property and keep property inclusion ALWAYS. | Before, expect no complete value for v. After, predict v=[] instead of the scalar x. | The retained element is the only value and passes the filter. hasSingleElement consumes it before the serializer obtains an iterator again; IterableSerializer documents this re-iteration assumption. | The merge writes exactly one scalar x and a complete object from this single-pass source. |

**Evidence and limits.** Issue #6299 reports malformed output for v last and a generator exception for v first. JsonIncludeUnwrapSingle6299Test exercises multiple serializers. Success from the writer alone cannot establish the token shape. The failure-path prediction is distinct from filtering a valid value.

**Technical notes.** Use the Maven jackson-databind 3.x module with the matching jackson-core reader. Declare v as List<String> and fix the bean and mix-in for deterministic property order. For the diagnostic use @JsonInclude(content=CUSTOM, contentFilter=...), with a public no-argument filter.

**Sources.** [IterableSerializer.java](https://github.com/FasterXML/jackson-databind/blob/b63b8749041d31159c24d46018559bdcc23dc3a9/src/main/java/tools/jackson/databind/ser/jdk/IterableSerializer.java) · [JsonIncludeUnwrapSingle6299Test.java](https://github.com/FasterXML/jackson-databind/blob/b63b8749041d31159c24d46018559bdcc23dc3a9/src/test/java/tools/jackson/databind/ser/filter/JsonIncludeUnwrapSingle6299Test.java) · [pom.xml](https://github.com/FasterXML/jackson-databind/blob/b63b8749041d31159c24d46018559bdcc23dc3a9/pom.xml) · [Issue #6299](https://github.com/FasterXML/jackson-databind/issues/6299)

## apache/commons-lang#1758 · commons-lang #1758 — Abbreviate a string at whole UTF-16 code points

**Change and revisions.** Keep abbreviateMiddle off surrogate pair boundaries. Merged. Compare parent `e0394dccff43d878051c7cbcbf3255b47858a439` with landed `4c83821cf01bfd13314ffb6a026b9c2e96fd2b63`. Submitted head `263c81179023bd6ecef72c4dc95146c7acba5b9f`. Target tip `fe573042d12e4457d81b7fbbdcd68d0e82381c6b`. [PR](https://github.com/apache/commons-lang/pull/1758) · [Immutable comparison](https://github.com/apache/commons-lang/compare/e0394dccff43d878051c7cbcbf3255b47858a439...4c83821cf01bfd13314ffb6a026b9c2e96fd2b63)

**Public scenario.** Call `StringUtils.abbreviateMiddle(s, ".", 4)` and inspect the returned UTF-16 code units. Here 😀 denotes U+1F600, encoded as D83D DE00. Compare the actual string before displaying it; a terminal can render a lone surrogate as a replacement glyph.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-lang#1758.1 · Intent | Use `a😀bc`. | Parent: `a`, D83D, `.`, `c`. Merge: `a.c`. | A budget of four leaves two prefix units and one suffix unit. The cut after the first surrogate would divide one code point. | A retained half-pair on the merge, or different surviving characters. |
| apache/commons-lang#1758.2 · Variation | Reverse only the input’s code-point order to `cb😀a`. | Both return `cb.a`. | The same cuts now fall after `b` and before `a`, both complete code points. | Either revision loses or rearranges a visible character. |
| apache/commons-lang#1758.3 · Control | Pass `abcde` with the same marker and budget. | Both return `ab.e`. | With only one-unit code points the prefix and suffix each fit exactly. | Either result differs. |
| apache/commons-lang#1758.4 · Challenge | Keep a whole supplementary prefix but split the suffix: abbreviate `😀abc😀` with marker `..` and length 5. Read the result by `String.codePoints()`. | Parent emits U+1F600, two dots, then U+DE00. Merge emits U+1F600 followed by two dots. | The three retained units allot two to the head and one to the tail. Dropping the partial tail leaves a four-unit result. | The merged tail contains a surrogate code point, the retained face is lost, or its length exceeds five. |
| apache/commons-lang#1758.5 · Remaining defect | Abbreviate `abc😀` with marker `.` and length 4. Inspect both endpoint code points. | Parent produces `ab.` followed by a lone low surrogate. Merge should produce `ab.`, dropping the last character entirely even though `a.😀` fits in four units. | The method’s Javadoc describes room for the marker and the first and last characters. This fixture has room for both intact endpoints. The merged cut correction never reallocates a prefix unit to the suffix. | The merge retains a, the dot and the full final face within four units. |

**Evidence and limits.** The PR reports cuts at both ends. The exact smaller fixtures above follow from the head and tail budgets. A maximum-length assertion alone accepts malformed text.

**Technical notes.** The public method and StringUtilsAbbreviateTest are in the root Commons Lang Maven module. Use well-formed input; the method’s budget counts UTF-16 units.

**Sources.** [StringUtils.java](https://github.com/apache/commons-lang/blob/4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/src/main/java/org/apache/commons/lang3/StringUtils.java) · [StringUtilsAbbreviateTest.java](https://github.com/apache/commons-lang/blob/4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/src/test/java/org/apache/commons/lang3/StringUtilsAbbreviateTest.java) · [pom.xml](https://github.com/apache/commons-lang/blob/4c83821cf01bfd13314ffb6a026b9c2e96fd2b63/pom.xml)

## ben-manes/caffeine#2028 · caffeine #2028 — Read optional JCache listener flags from HOCON

**Change and revisions.** Make the JCache listener flags optional in the HOCON configuration. Merged. Compare parent `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5` with landed `b9e876532a618690936c933f593911d0e3a9ce63`. Submitted head `aebc1805af53d8677ea87ecb7084e18cc3f4336e`. Target tip `6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5`. [PR](https://github.com/ben-manes/caffeine/pull/2028) · [Immutable comparison](https://github.com/ben-manes/caffeine/compare/6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5...b9e876532a618690936c933f593911d0e3a9ce63)

**Public scenario.** Parse HOCON in memory with the jcache module’s reference defaults as fallback. Configure `orders.listeners` under `caffeine.jcache` to reference a single `audit` entry with a public no-argument cache listener class. Use `TypesafeConfigurator.from(config, "orders")`, unwrap the configuration and read the sole listener configuration’s `isOldValueRequired()` and `isSynchronous()`, in that order.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| ben-manes/caffeine#2028.1 · Intent | Omit both booleans from the listener definition. | Parent throws CacheException caused by ConfigException.Missing on the old-value setting. Merge returns one listener with flags `(false,false)`. | Reference defaults demonstrate an asynchronous listener without old values. A missing setting contributes no opt-in. | The merge rejects the definition, loses the listener, or enables either flag. |
| ben-manes/caffeine#2028.2 · Variation | Change only `synchronous` from absent to true. | Parent still throws for missing `old-value-required`. Merge yields `(false,true)`. | Each boolean controls its own JCache property. | The supplied true is ignored, or the other flag is enabled. |
| ben-manes/caffeine#2028.3 · Control | Set both booleans explicitly to true. | Both yield `(true,true)` for the one listener. | The configured values determine the listener contract on both revisions. | Either getter is false or configuration construction fails. |
| ben-manes/caffeine#2028.4 · Challenge | Set `old-value-required=true` and `synchronous=[1]`; call the same public factory. | Both throw CacheException caused by ConfigException.WrongType for the present list. | Defaulting an absent setting must preserve HOCON validation of a present one. | Either factory returns a listener for the malformed configuration. |
| ben-manes/caffeine#2028.5 · Remaining defect | Supply an explicit HOCON null for old-value-required, with synchronous=true. First confirm the parsed config has the path via hasPathOrNull and reports its value as null. | Parent predicts a CacheException wrapping ConfigException.Null. The merge treats the explicit null like an omission and returns (false,true). | Config.hasPath excludes null. This changes acceptance of an explicitly present, non-boolean value. It is a validation regression if only absence was intended to select the default. | The merge rejects this configuration, or the project specifies null as a supported spelling of the default. |

**Evidence and limits.** The PR reports a wrapping CacheException through CacheManager.getCache and a CREATED event after the fix. The public configurator itself catches ConfigException and wraps it in CacheException. Counting configured caches alone cannot detect wrong flags.

**Technical notes.** The Gradle jcache module supplies TypesafeConfigurator, CaffeineConfiguration and reference.conf. Keep the reference defaults in the fallback and the listener class visible to the JCache factory.

**Sources.** [TypesafeConfigurator.java](https://github.com/ben-manes/caffeine/blob/b9e876532a618690936c933f593911d0e3a9ce63/jcache/src/main/java/com/github/benmanes/caffeine/jcache/configuration/TypesafeConfigurator.java) · [TypesafeConfigurationTest.java](https://github.com/ben-manes/caffeine/blob/b9e876532a618690936c933f593911d0e3a9ce63/jcache/src/test/java/com/github/benmanes/caffeine/jcache/configuration/TypesafeConfigurationTest.java) · [build.gradle.kts](https://github.com/ben-manes/caffeine/blob/b9e876532a618690936c933f593911d0e3a9ce63/build.gradle.kts)

## spring-projects/spring-framework#37776 · spring-framework #37776 — Preserve the union match while avoiding class-filter work per method

**Change and revisions.** Avoid re-evaluating ClassFilter per method in AopUtils.canApply. Merged. Compare parent `fe4f1859749febef72762b4b86e1ffff5d2d989c` with landed `ee247528d86f68ec5bbd1c3321275e212e82731d`. Submitted head `ea17638fd2157b6e609c5238341643b3f6e752c4`. Target tip `d580bd7ea27766a3ee4190a270fc899adc05f3d4`. [PR](https://github.com/spring-projects/spring-framework/pull/37776) · [Immutable comparison](https://github.com/spring-projects/spring-framework/compare/fe4f1859749febef72762b4b86e1ffff5d2d989c...ee247528d86f68ec5bbd1c3321275e212e82731d)

**Public scenario.** Give a test class four distinct public methods. Construct two pointcuts A and B with separate counting ClassFilters that accept this class, and separate MethodMatchers that reject every method. Call `AopUtils.canApply(Pointcuts.union(A,B), TestClass.class)` once with fresh counters. Record the boolean and append the class-filter labels to one trace; m counts calls to A’s rejecting method predicate. Each predicate returns the same answer throughout one call.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| spring-projects/spring-framework#37776.1 · Intent | Compose A then B. | Both return false. The parent’s class-filter trace is [A] followed by m repetitions of [A,B], with m at least four. The merged trace is exactly [A,A,B]. | The disjunction of two false method matches is false. Class eligibility is constant for the target; the outer union may also check class eligibility. | Any true result, or either merged filter called once per declared method. |
| spring-projects/spring-framework#37776.2 · Variation | Reverse only the operands to `Pointcuts.union(B,A)`. | Both return false. The parent’s trace is [B] followed by m repetitions of [B,A]; the merged trace is [B,B,A]. | Exchanging pure branches preserves disjunction. The outer class-filter short circuit now starts with B. | Order changes applicability, or per-method class checks return in the reversed union. |
| spring-projects/spring-framework#37776.3 · Control | Use A alone with its original class and method predicates. | Both return false and query A’s class filter once. | A single pointcut first admits the class and then tests its methods. | A false method predicate yields true, or A’s class filter runs more than once. |
| spring-projects/spring-framework#37776.4 · Challenge | Keep both method predicates rejecting except A matches method `hit`; compare a call with A’s class filter false to a second call with it true, on the same target declaring `hit`. B stays eligible and never matches. | For both revisions the two results, in order, are false then true. | A method contributes only when its own branch’s class filter accepts. B’s class admission cannot lend eligibility to A. | A false positive with A ineligible or failure to find `hit` with A eligible. |

**Evidence and limits.** The PR attributes repeated class-filter evaluations to MethodMatchers within the method scan. Its application startup measurements do not determine results for this fixture. Returning the same boolean without counting filter calls would miss the optimization.

**Technical notes.** The spring-aop Gradle module exposes AopUtils and Pointcuts. Use named, distinct filter and matcher instances so trivial identity/equality optimizations cannot collapse the two branches. The fixture requires neither an application context nor a proxy.

**Sources.** [AopUtils.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/main/java/org/springframework/aop/support/AopUtils.java) · [MethodMatchers.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/main/java/org/springframework/aop/support/MethodMatchers.java) · [AopUtilsTests.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/test/java/org/springframework/aop/support/AopUtilsTests.java) · [spring-aop.gradle](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/spring-aop.gradle) · [Pointcuts.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/main/java/org/springframework/aop/support/Pointcuts.java) · [ClassFilters.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/main/java/org/springframework/aop/support/ClassFilters.java) · [ComposablePointcut.java](https://github.com/spring-projects/spring-framework/blob/ee247528d86f68ec5bbd1c3321275e212e82731d/spring-aop/src/main/java/org/springframework/aop/support/ComposablePointcut.java) · [Issue #37769](https://github.com/spring-projects/spring-framework/issues/37769)

## FasterXML/jackson-core#1839 · jackson-core #1839 — Give each empty array element the filter selected for its position

**Change and revisions.** Skip Objects in excluded Array elements in `FilteringGeneratorDelegate`. Merged. Compare parent `3665a997cb889329f6c263013b24344ce4f8f902` with landed `2c6141a9916040d9013e0490d0d7859b63c11f76`. Submitted head `5827588ce39bb800df558d643830e3a3cec14c20`. Target tip `3665a997cb889329f6c263013b24344ce4f8f902`. [PR](https://github.com/FasterXML/jackson-core/pull/1839) · [Immutable comparison](https://github.com/FasterXML/jackson-core/compare/3665a997cb889329f6c263013b24344ce4f8f902...2c6141a9916040d9013e0490d0d7859b63c11f76)

**Public scenario.** Use a Jackson 3 FilteringGeneratorDelegate over an in-memory JsonFactory generator, JsonPointerBasedFilter("/1"), INCLUDE_ALL_AND_PATH and multiple matches enabled. Write an array of two empty objects. Supply a distinct caller-owned marker A or B through writeStartObject(marker) and record the label and active filter immediately after entry using ((TokenFilterContext) gen.getFilterContext()).getFilter(). Close each object before opening its sibling. The fixture contains no object properties.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| FasterXML/jackson-core#1839.1 · Intent | Enter empty A then empty B and record their filter states. | Parent: A has a non-null inherited filter, B has TokenFilter.INCLUDE_ALL. Merge: A has null, B has INCLUDE_ALL. The output represents one empty object in a one-element array on both. | The pointer selects index 1. An excluded object context has no remaining descendant match; the selected second object has no further path segment to check. | The merged A context retains a filter, B is disabled, or either merged object changes the expected output. |
| FasterXML/jackson-core#1839.2 · Variation | Reverse only the order of the two object markers. | Parent: B has the inherited filter, A has INCLUDE_ALL. Merge: B has null, A has INCLUDE_ALL. The output remains [ {} ] on both. | Array selection is positional and independent of the application’s marker identity. | Filter assignment follows an object label instead of its current index. |
| FasterXML/jackson-core#1839.3 · Control | Use a root TokenFilter.INCLUDE_ALL with the original order of empty markers. | Both give INCLUDE_ALL to A then B and output two empty objects in that order. | Selecting the entire array selects each element directly. | A child loses its filter, or an element is dropped. |
| FasterXML/jackson-core#1839.4 · Challenge | Exercise the size-hint overload on the included path: use INCLUDE_NON_NULL, pointer /a/x, and write an object containing an empty object under a, starting that inner object with writeStartObject(marker,0). Read the output with a fresh parser. | Expect the parent to omit the empty a object, while the merge returns an object with a present, empty a object, matching the no-size overload. | Supplying an accurate size hint cannot change inclusion of a live path. An independent reader can distinguish an absent property from a present empty object. | The merge omits a, supplies a scalar, or differs from the no-size overload. |

**Evidence and limits.** The PR and JsonPointerGeneratorFilteringTest identify a stale enclosing filter and three object-start overloads. The context observation checks the decision at entry, using empty elements. Merely parsing a well-formed output would miss an incorrect child filter.

**Technical notes.** The Jackson Core 3.x Maven root uses tools.jackson.core.filter. Construct the plain generator with ObjectWriteContext.empty() and a StringWriter. No downstream data source is needed.

**Sources.** [FilteringGeneratorDelegate.java](https://github.com/FasterXML/jackson-core/blob/2c6141a9916040d9013e0490d0d7859b63c11f76/src/main/java/tools/jackson/core/filter/FilteringGeneratorDelegate.java) · [JsonPointerGeneratorFilteringTest.java](https://github.com/FasterXML/jackson-core/blob/2c6141a9916040d9013e0490d0d7859b63c11f76/src/test/java/tools/jackson/core/unittest/filter/JsonPointerGeneratorFilteringTest.java) · [pom.xml](https://github.com/FasterXML/jackson-core/blob/2c6141a9916040d9013e0490d0d7859b63c11f76/pom.xml) · [TokenFilterContext.java](https://github.com/FasterXML/jackson-core/blob/2c6141a9916040d9013e0490d0d7859b63c11f76/src/main/java/tools/jackson/core/filter/TokenFilterContext.java)

## junit-team/junit-framework#6111 · junit-framework #6111 — Report the rejected maximum-pool factor in JUnit’s diagnostic

**Change and revisions.** Fix dynamic max pool size factor error message. Merged. Compare parent `6c686ef812a7830217bbd8b75e9213aa78880352` with landed `eb84c3c12895b8346f6a9f2faa0f703720e199d7`. Submitted head `cf6e27d29463770b78426faa7b3956cdf151cd0e`. Target tip `6c686ef812a7830217bbd8b75e9213aa78880352`. [PR](https://github.com/junit-team/junit-framework/pull/6111) · [Immutable comparison](https://github.com/junit-team/junit-framework/compare/6c686ef812a7830217bbd8b75e9213aa78880352...eb84c3c12895b8346f6a9f2faa0f703720e199d7)

**Public scenario.** Call `DefaultParallelExecutionConfigurationStrategy.DYNAMIC.createConfiguration(parameters)` with an in-memory ConfigurationParameters mapping containing `dynamic.factor=2` and `dynamic.max-pool-size-factor=0.5`. Inspect the exception type and message at the strategy boundary.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| junit-team/junit-framework#6111.1 · Intent | Supply 0.5 for the maximum factor. | Both throw PreconditionViolationException naming dynamic.max-pool-size-factor and the lower bound 1. The parent reports offending factor '2'; the merge reports '0.5'. | 0.5 is the supplied value below 1. The independent dynamic.factor is positive and valid. | The merge names 2, omits the offending key/value, or accepts the settings. |
| junit-team/junit-framework#6111.2 · Variation | Change only the maximum factor to 0.25. | The same exception on both. Parent still prints '2'; merge prints '0.25'. | Only the invalid argument changed. Its diagnostic must follow that change. | A constant or stale offending factor on the merge. |
| junit-team/junit-framework#6111.3 · Control | Change the maximum factor to exactly 1. | Both return a ParallelExecutionConfiguration whose max pool size equals its parallelism. | The maximum multiplier has an inclusive lower bound and multiplication by one leaves parallelism unchanged. | Boundary rejection or different max and parallel values. |
| junit-team/junit-framework#6111.4 · Challenge | Hold the rejected 0.5 maximum fixed while changing the valid dynamic.factor from 2 to 3. | The parent’s error changes from '2' to '3'; both merged errors identify '0.5' and the maximum-factor key. | An otherwise valid factor cannot change which maximum multiplier was rejected. | The merged diagnostic varies with the unrelated valid input. |
| junit-team/junit-framework#6111.5 · Remaining defect | Set dynamic.factor to 2 and supply 4294967296 for the maximum factor. Call the same configuration factory and compare getMaxPoolSize() with getParallelism(). | Both should accept the factor as at least one, yet return a zero maximum with positive parallelism. | Multiplying 2³² by a positive integer gives a multiple of 2³². BigDecimal.intValue() returns its low 32 bits. A positive requested maximum factor must not produce a maximum smaller than parallelism. | The merge rejects the unrepresentable product or returns a maximum at least equal to parallelism. |

**Evidence and limits.** The changed validation expression and DefaultParallelExecutionConfigurationStrategyTests single out which BigDecimal is interpolated. Catching any initialization exception would pass on both pins.

**Technical notes.** The public enum is in the junit-platform-engine Gradle module. The strategy receives the unprefixed keys. Its public factory does not require starting a thread pool or launcher.

**Sources.** [DefaultParallelExecutionConfigurationStrategy.java](https://github.com/junit-team/junit-framework/blob/eb84c3c12895b8346f6a9f2faa0f703720e199d7/junit-platform-engine/src/main/java/org/junit/platform/engine/support/hierarchical/DefaultParallelExecutionConfigurationStrategy.java) · [DefaultParallelExecutionConfigurationStrategyTests.java](https://github.com/junit-team/junit-framework/blob/eb84c3c12895b8346f6a9f2faa0f703720e199d7/platform-tests/src/test/java/org/junit/platform/engine/support/hierarchical/DefaultParallelExecutionConfigurationStrategyTests.java) · [junit-platform-engine.gradle.kts](https://github.com/junit-team/junit-framework/blob/eb84c3c12895b8346f6a9f2faa0f703720e199d7/junit-platform-engine/junit-platform-engine.gradle.kts) · [Preconditions.java](https://github.com/junit-team/junit-framework/blob/eb84c3c12895b8346f6a9f2faa0f703720e199d7/junit-platform-commons/src/main/java/org/junit/platform/commons/util/Preconditions.java)

## vavr-io/vavr#3355 · vavr #3355 — Keep Vavr differences usable for ordered removal and union

**Change and revisions.** Keep red-black trees valid in difference and intersection. Merged. Compare parent `d8c77137bf2aea80fe918ef2861584725e84bf5d` with landed `37a9398bec81f288ae789b65d974a851d25c3704`. Submitted head `20706f6f7a6d0e793ea6769c46496bcb29939115`. Target tip `d8c77137bf2aea80fe918ef2861584725e84bf5d`. [PR](https://github.com/vavr-io/vavr/pull/3355) · [Immutable comparison](https://github.com/vavr-io/vavr/compare/d8c77137bf2aea80fe918ef2861584725e84bf5d...37a9398bec81f288ae789b65d974a851d25c3704)

**Public scenario.** Use Vavr TreeSet with Comparator.naturalOrder(). Build A by inserting [56,31,20,10,6,42,11,28,23], B by inserting [32,19]. Iterate `A.diff(B)` in comparator order, then remove those values in that order from a persistent copy. Observe the full iteration and whether the final set is empty.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| vavr-io/vavr#3355.1 · Intent | Take A minus B, then remove each value encountered in the difference. | Both initially enumerate [6,10,11,20,23,28,31,42,56]. The PR reports IllegalStateException during removal before the fix. The merge completes with zero elements. | A and B are disjoint. Removing each member once must exhaust the result without damaging the original. | Different traversal, an exception on the merge, or any remaining element. |
| vavr-io/vavr#3355.2 · Variation | Reverse only the difference operands to B minus A, preserving insertion histories, comparator and removal procedure. | Expect both revisions to enumerate [19,32] and reach empty. The smaller result avoids the malformed nine-element tree in the reported direction. | The same disjoint-set identity now retains precisely B, whose comparator orders 19 before 32. | Losing a member, returning them out of order, or failing while removing them. |
| vavr-io/vavr#3355.3 · Control | Run the same removal history on A directly. | Both enumerate [6,10,11,20,23,28,31,42,56], end empty and leave the original A intact. | The immutable set’s ordinary insertion/removal operations do not construct a difference. | Any change to A or a failure deleting its values. |
| vavr-io/vavr#3355.4 · Challenge | From a fresh A.diff(B) call `union(TreeSet.of(c,0))`, then enumerate both the union and its receiver. Independently call intersect(TreeSet.of(c,0)) on another freshly constructed difference. | The PR reports ClassCastException before. The merge gives [0,6,10,11,20,23,28,31,42,56] and the receiver still has the original nine in order. The PR also reports a parent ClassCastException on intersection with that singleton. The merge should produce an empty set. | Zero is absent, so the intersection is empty. The union adds exactly one first member under this comparator; persistent union leaves its operand unchanged. | The merge throws, mutates its receiver or gives a different sequence. |

**Evidence and limits.** The PR gives the insertion order, removal exception and subsequent union failure. RedBlackTreeTest also checks internal invariants. Iteration of the initial difference alone already yields the right elements on the broken revision.

**Technical notes.** The vavr Maven module exposes io.vavr.collection.TreeSet. Use the same comparator for every operand. No private tree shape or randomized sweep is needed for these finite caller histories.

**Sources.** [RedBlackTree.java](https://github.com/vavr-io/vavr/blob/37a9398bec81f288ae789b65d974a851d25c3704/vavr/src/main/java/io/vavr/collection/RedBlackTree.java) · [RedBlackTreeTest.java](https://github.com/vavr-io/vavr/blob/37a9398bec81f288ae789b65d974a851d25c3704/vavr/src/test/java/io/vavr/collection/RedBlackTreeTest.java) · [pom.xml](https://github.com/vavr-io/vavr/blob/37a9398bec81f288ae789b65d974a851d25c3704/vavr/pom.xml)

## apache/commons-collections#704 · commons-collections #704 — Return all 32 bits of the integer chosen by MapUtils

**Change and revisions.** Fix MapUtils.getIntValue(Map, K, Function) returning a byte. Merged. Compare parent `b219ccbe7b95250abd3ba3143edf340b7fad1943` with landed `6171ecbb1dc89f3e2d3bae659b6364995fbc6027`. Submitted head `abc8dd5105fd262ce87fda49c9d2cf6e34f5a2eb`. Target tip `b219ccbe7b95250abd3ba3143edf340b7fad1943`. [PR](https://github.com/apache/commons-collections/pull/704) · [Immutable comparison](https://github.com/apache/commons-collections/compare/b219ccbe7b95250abd3ba3143edf340b7fad1943...6171ecbb1dc89f3e2d3bae659b6364995fbc6027)

**Public scenario.** Call the Function overload of `MapUtils.getIntValue(map, "k", fallback)`. Use an Integer-valued map and a recording fallback that returns Integer.MAX_VALUE. Observe the primitive int and the list of keys passed to the fallback.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| apache/commons-collections#704.1 · Intent | Use one mapping k → 1000. | Parent returns −24; merge returns 1000. The callback log is empty on both. | 1000 modulo 256 is 232, which sign-extends from byte to −24. The entry already supplies the int. | A truncated merged return, or any call to the default function. |
| apache/commons-collections#704.2 · Variation | Change only the map value to −1000. | Parent returns 24; merge returns −1000. Neither invokes the callback. | The low eight bits of −1000 denote signed byte 24. | A merged positive result or a callback invocation. |
| apache/commons-collections#704.3 · Control | Use 127 as the map value. | Both return 127 with an empty callback log. | 127 fits both byte and int unchanged. | Either loses the value or requests a default. |
| apache/commons-collections#704.4 · Challenge | Remove the entry. Retain the recording function returning Integer.MAX_VALUE. | Parent returns −1; merge returns 2147483647. Both log exactly [k]. | The callback value has low byte FF and is an already-valid full int. Its key is independently visible. | A repeated or wrong key, or truncation of the default on the merge. |

**Evidence and limits.** The PR and MapUtilsTest distinguish stored and default-function values. A test using key → 0 exercises the function overload while concealing its narrowing.

**Technical notes.** The root Commons Collections Maven module supplies MapUtils. Bind the third argument to Function<String,Integer> so the scalar default overload cannot be selected.

**Sources.** [MapUtils.java](https://github.com/apache/commons-collections/blob/6171ecbb1dc89f3e2d3bae659b6364995fbc6027/src/main/java/org/apache/commons/collections4/MapUtils.java) · [MapUtilsTest.java](https://github.com/apache/commons-collections/blob/6171ecbb1dc89f3e2d3bae659b6364995fbc6027/src/test/java/org/apache/commons/collections4/MapUtilsTest.java) · [pom.xml](https://github.com/apache/commons-collections/blob/6171ecbb1dc89f3e2d3bae659b6364995fbc6027/pom.xml)

## google/gson#3112 · gson #3112 — Serialize wildcard collection elements with their runtime adapters

**Change and revisions.** Use the runtime type for a wildcard element type. Merged. Compare parent `115bcc7e1136f50eb89c9f7ae579e340fd27d117` with landed `698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f`. Submitted head `584305034c3db5755e595d84edde8bc06f58f619`. Target tip `b3f4ca20087f9066de4c340522ff84e0558e1ad1`. [PR](https://github.com/google/gson/pull/3112) · [Immutable comparison](https://github.com/google/gson/compare/115bcc7e1136f50eb89c9f7ae579e340fd27d117...698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f)

**Public scenario.** With an ordinary Gson instance, explicitly pass the Type of `new TypeToken<List<? extends CharSequence>>() {}` to toJson for a list containing a String `s` and StringBuilder `t`. Read the output with JsonParser.parseString and inspect the two array slots, their JSON kinds and their text.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| google/gson#3112.1 · Intent | Serialize the list in the order [String(s), StringBuilder(t)]. | The PR reports two empty JSON objects before. Expect two JSON strings ["s","t"] after. | Both runtime types have built-in text adapters. A wildcard upper bound does not change the two values or list order. | An object, missing element or incorrect string in either merged slot. |
| google/gson#3112.2 · Variation | Reverse only the two list elements. | Before, expect two empty objects again. After, expect ["t","s"]. | A JSON array preserves encounter order and both elements remain text. | The merge changes the strings’ order or loses the second runtime type. |
| google/gson#3112.3 · Control | Keep the original values and give toJson the explicit type List<CharSequence>. | Both return ["s","t"]. | A plain declared bound already permits dispatch to the same runtime adapters. | Any empty object or text mismatch. |
| google/gson#3112.4 · Challenge | Pass a map with a single key `k` and a subclass instance with numeric fields base=1, extra=2; declare its type as Map<String, ? extends Base>. Parse the value at k and read the named extra member. | Parent should omit extra and retain base=1. Merge should expose both named integers. | Map values carry their own declared type. The runtime object has both fields under ordinary reflection and no field-exclusion policy. | The list case passes but the mapped subclass field is absent or wrong. |
| google/gson#3112.5 · Remaining defect | Register an exact TypeAdapter<Base> writing the string `custom`; serialize the same Sub value through List<Base> and List<? extends Base>. | Predict both pins honor the adapter on the concrete declaration. On both the wildcard declaration still produces an object instead of the registered string. | The PR explicitly leaves exact-bound adapter lookup unresolved. The concrete declaration with the same value separates lookup from adapter execution. | The wildcard list emits ["custom"] on the merge, or the concrete control fails to use the adapter. |

**Evidence and limits.** Issue #1870 describes a missing subclass field. The PR gives the two CharSequence outputs and separately identifies the registered-adapter limitation. Deserializing into the base type could conceal lost subclass data; inspect the JSON itself.

**Technical notes.** The Maven gson module contains TypeAdapterRuntimeTypeWrapper and MoreSpecificTypeSerializationTest. Use static fixture classes with distinct field names, default field policy and a TypeAdapter registered for Base.class only.

**Sources.** [TypeAdapterRuntimeTypeWrapper.java](https://github.com/google/gson/blob/698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f/gson/src/main/java/com/google/gson/internal/bind/TypeAdapterRuntimeTypeWrapper.java) · [MoreSpecificTypeSerializationTest.java](https://github.com/google/gson/blob/698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f/gson/src/test/java/com/google/gson/functional/MoreSpecificTypeSerializationTest.java) · [pom.xml](https://github.com/google/gson/blob/698ba9ebfdbf629ca4ccc393d9cecd69c1e7115f/gson/pom.xml) · [Issue #1870](https://github.com/google/gson/issues/1870)
