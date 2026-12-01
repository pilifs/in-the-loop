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
