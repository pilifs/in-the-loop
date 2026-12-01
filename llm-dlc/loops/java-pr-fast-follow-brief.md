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
