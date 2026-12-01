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
