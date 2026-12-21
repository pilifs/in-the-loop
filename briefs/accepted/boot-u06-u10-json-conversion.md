---
format: durable-brief/v1
briefId: boot-u06-u10-json-conversion
revision: 3
definitionSha256: 221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747
predecessor: 315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236
recordKind: runnable
---

# Spring Boot U06–U10 · JSON values and period conversion

**5 merged pull requests · 21 claims · spring-projects/spring-boot**

## Objective

Follow text across a second boundary. An integer can look correct on screen after losing precision, a valid JSON object can rename the wrong field, and a formatted period must be usable by a caller that parses it back.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U06** | [#52179](https://github.com/spring-projects/spring-boot/pull/52179) | Preserve integer values across separator whitespace |
| **U07** | [#52182](https://github.com/spring-projects/spring-boot/pull/52182) | Keep quoted braces separate from JSON structure |
| **U08** | [#52843](https://github.com/spring-projects/spring-boot/pull/52843) | Rename a nested JSON field after an empty key |
| **U09** | [#51464](https://github.com/spring-projects/spring-boot/pull/51464) | Keeping a supplementary character across JSON appends |
| **U10** | [#51892](https://github.com/spring-projects/spring-boot/pull/51892) | Formatting a zero period in weeks |

## Setup and shared fixtures

Use the pinned core module. Select the parser explicitly so a transitive JSON library cannot take its place. Capture runtime numeric types, ordered names, code points and byte lengths before turning anything into display text.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1.** U06 and U07 use one explicitly constructed `BasicJsonParser` with an input string and an ordered tree recorder. Save each scalar’s class as well as its value.

**EW-2.** Share the independent value and text comparisons with U08 and U09. Keep their writer and encoder inputs separate. Feeding the writer back through the parser under test could make two errors cancel out.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U06 · spring-projects/spring-boot#52179 — Preserve integer values across separator whitespace

Whitespace before a list comma should leave both the numeric representation and the value that a Java consumer receives unchanged.

**Merged [#52179](https://github.com/spring-projects/spring-boot/pull/52179)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/686fa06c0e1d285a87dc13c8669f04b1fb7716f3...a6332d94a1f07bbe302db96c7e03022f95f238c9) · [Routing](#comparison-index)

Parent `686fa06c0e1d285a87dc13c8669f04b1fb7716f3` → landed `a6332d94a1f07bbe302db96c7e03022f95f238c9`

**Public scenario.** Use `new BasicJsonParser().parseList` on each JSON string. For each index in order capture the element's class, value and `Number.longValue()`. Compare with the list from the same text with only the space before the comma removed.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U06.1 · Intent | Parse `[1 ,2]`. | `[Double(1.0), Long(2)]` → `[Long(1), Long(2)]`. | The extra space belongs to the separator. The same parser on `[1,2]` supplies the representation for the two integral tokens. | The first merged number still has a different class from the compact form. |
| U06.2 · Variation | Reverse the numbers alone, keeping the space in its original slot in `[2 ,1]`. | `[Double(2.0), Long(1)]` → `[Long(2), Long(1)]`. | The array retains its order and the only disputed whitespace now follows 2. | The wrong type tracks the value 1 across positions, or the merge swaps the numbers back. |
| U06.3 · Control | Parse compact `[1,2]`. | Both yield `Long(1)` followed by `Long(2)`. | Each decimal integer is representable exactly by `Long.valueOf`. | Either compact result contains a floating-point number. |
| U06.4 · Challenge | Parse `[9007199254740993 ,2]` and read the first `longValue()` alongside its class. | `Double` giving `9007199254740992` → `Long` giving `9007199254740993`. The second element stays `Long(2)`. | The first number is one above 2 to the power 53. It fits in a long but rounds down in the nearest-even binary64 conversion. | The merge agrees on small integers yet loses the low bit of this one. |

**Evidence and limits.** The PR reports the class difference on the small input. The shared regression compares the compact and spaced lists. The large-value prediction follows from Java numeric conversion. Comparing only the small numbers' `longValue()` results would conceal the change.

**Technical notes.** `core/spring-boot`, `org.springframework.boot.json.BasicJsonParser`. Instantiate the basic implementation directly to avoid classpath-dependent parser selection. The type claim is relative to Boot's compact integer behavior, since JSON does not prescribe a Java class.

**Earlier work and fixture.** EW-1 and EW-2 add numeric classes and a large integer to the parser recorder. No prior parser fixture matched this question.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/686fa06c0e1d285a87dc13c8669f04b1fb7716f3/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [BasicJsonParser.java](https://github.com/spring-projects/spring-boot/blob/a6332d94a1f07bbe302db96c7e03022f95f238c9/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [AbstractJsonParserTests.java](https://github.com/spring-projects/spring-boot/blob/a6332d94a1f07bbe302db96c7e03022f95f238c9/core/spring-boot/src/test/java/org/springframework/boot/json/AbstractJsonParserTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/a6332d94a1f07bbe302db96c7e03022f95f238c9/core/spring-boot/build.gradle)

**Implementation Git blobs.** `aab629c5ab0dfcead66c386287567469733a2a60` → `764793ea40bb506e6d5e45bfd24e072bee74e9dd`

## U07 · spring-projects/spring-boot#52182 — Keep quoted braces separate from JSON structure

A literal delimiter inside a JSON string should leave the following list element or nested field in its own location.

**Merged [#52182](https://github.com/spring-projects/spring-boot/pull/52182)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/14793c32c8e17333b38dbc52b751054ed1ad0951...ff4b7a2f6004207d08693c8115dacb47a9e1f758) · [Routing](#comparison-index)

Parent `14793c32c8e17333b38dbc52b751054ed1ad0951` → landed `ff4b7a2f6004207d08693c8115dacb47a9e1f758`

**Public scenario.** Use a fresh `BasicJsonParser`. For `parseList` read the size and each string in order. For `parseMap`, inspect the outer names in iteration order and follow `b` into its map before looking up `e`. Supply JSON text exactly as shown, without another parser pre-decoding it.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U07.1 · Intent | Parse `["{","baz"]`. | One string containing `{","baz` → two strings `{` then `baz`. | Both quotation pairs are closed. The intervening comma separates two top-level array members. | The merged list has one combined string or loses the brace. |
| U07.2 · Variation | Reverse only the two elements to `["baz","{"]`. | Both return two strings, `baz` then `{`. | The separator now precedes the brace and the quoted brace remains data. | Either parser joins the strings or drops the final literal. |
| U07.3 · Control | Substitute the ordinary letter `x` for the original brace in `["x","baz"]`. | Both return `x` followed by `baz`. | Plain quoted values occupy two unambiguous slots. | Either result changes order, length or text. |
| U07.4 · Challenge | Call `parseMap` with `{"a":"}","b":{"c":"d","e":"f"}}`. | Outer keys `a,b,e` and only `c` under `b` → outer keys `a,b` with `a` equal to `}` and `b` containing `c=d` then `e=f`. | The real braces surrounding the nested object enclose both fields. A quoted closing brace cannot end that object. | On the merge `e` occurs at the top level or `b.e` is missing despite the outer string being intact. |
| U07.5 · Remaining defect | Replace the original literal opening brace by its JSON escape in `["\u007b","baz"]`. Pass a literal backslash followed by `u007b` to the parser. | Both are predicted to give `u007b` then `baz`, losing equivalence to the literal-brace spelling. | JSON decodes this escape to `{`. Both tokenizers appear to consume the slash and copy the following text without converting the four hex digits. | Either revision returns the decoded brace followed by `baz` for the escaped form. |

**Evidence and limits.** The PR reports the joined string and misplaced field. The landed tests cover related quoted delimiters and the nested map. The escape row is an inferred limitation of this explicitly basic parser, outside the PR's reported examples. A count alone misses wrong text or a misplaced field.

**Technical notes.** `core/spring-boot`, `org.springframework.boot.json.BasicJsonParser`. Use the concrete class and its returned insertion-ordered maps. Construct the escaped input at runtime if necessary to prevent Java source Unicode translation from changing what reaches the parser.

**Earlier work and fixture.** EW-1 and EW-2 add quoted braces and an escaped spelling. Construct the backslash at runtime to prevent Java Unicode translation. No matching earlier parser result surfaced.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/14793c32c8e17333b38dbc52b751054ed1ad0951/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [BasicJsonParser.java](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java) · [AbstractJsonParserTests.java](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/src/test/java/org/springframework/boot/json/AbstractJsonParserTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/ff4b7a2f6004207d08693c8115dacb47a9e1f758/core/spring-boot/build.gradle)

**Implementation Git blobs.** `764793ea40bb506e6d5e45bfd24e072bee74e9dd` → `f9a809d50e7fffe49570b713951bc036ef280d5e`

## U08 · spring-projects/spring-boot#52843 — Rename a nested JSON field after an empty key

A name processor should receive the full path of a sibling after a map entry with an empty key.

**Merged [#52843](https://github.com/spring-projects/spring-boot/pull/52843)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e3f7b5b6192dd66b724a2b1149aadb0595229de7...936fa10b9e23e4f001fb7d47435021fb7be9c860) · [Routing](#comparison-index)

Parent `e3f7b5b6192dd66b724a2b1149aadb0595229de7` → landed `936fa10b9e23e4f001fb7d47435021fb7be9c860`

**Public scenario.** Build a `JsonWriter<Map<?, ?>>` with `JsonWriter.of`, `members.add()` and `members.applyingNameProcessor`. Have the callback record `path.toString()` for each `city`, rename an empty input key to `label`, rename precisely `payload.city` to `town` and keep other names. Call `writeToString` on ordered maps representing `{"payload":{"":"first","city":"Lyon"}}`. Inspect the callback trace and emitted members in sequence.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U08.1 · Intent | Write the empty key followed by the city inside `payload`. | Callback `city` and inner `{"label":"first","city":"Lyon"}` → `payload.city` and `{"label":"first","town":"Lyon"}`. | The city is still a direct child of the outer payload map. The callback rule fixes the output spelling for that location. | The merged callback sees a root-level city or the writer emits the unprocessed name. |
| U08.2 · Variation | Reverse only the two inner insertions. | Both see `payload.city` and write `{"town":"Lyon","label":"first"}` inside `payload`. | The first member now occurs before the empty input key. Its parent remains the same. | Either revision loses the path when city comes first or writes the fields in the opposite order. |
| U08.3 · Control | Replace the empty input key with `label`, keeping the original order. | Both see `payload.city` and write `{"label":"first","town":"Lyon"}` inside `payload`. | An ordinary sibling with the same emitted name provides a reference for the processor's scope. | A normal first key also causes a shortened path. |
| U08.4 · Challenge | Append a root `city` with value `Nice` after the original payload. | Paths `city, city` → `payload.city, city`. The inner Lyon field changes from `city` to `town` while the later root field stays `"city":"Nice"` on both. | The two occurrences have different parents. Only one meets the declared rename condition. | The merged output renames both occurrences, neither, or the outer one alone. |

**Evidence and limits.** The upstream example and test exercise a path filter. The name processor uses the same path during pair writing, so this callback trace and serialized rename are independent predictions. A check of values alone would miss the wrong field name.

**Technical notes.** `core/spring-boot`, `org.springframework.boot.json.JsonWriter`. Use `LinkedHashMap` at each level and a fresh callback trace for each write. Explicitly map the empty name to a nonempty output because this processor rejects an empty result.

**Earlier work and fixture.** `examples/627-boot-json-named-pairs` — Retain the ordered pair writer. EW-2 adds a nested object and records the full path as well as the final name.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e3f7b5b6192dd66b724a2b1149aadb0595229de7/core/spring-boot/src/main/java/org/springframework/boot/json/JsonValueWriter.java) · [JsonValueWriter.java](https://github.com/spring-projects/spring-boot/blob/936fa10b9e23e4f001fb7d47435021fb7be9c860/core/spring-boot/src/main/java/org/springframework/boot/json/JsonValueWriter.java) · [JsonWriterTests.java](https://github.com/spring-projects/spring-boot/blob/936fa10b9e23e4f001fb7d47435021fb7be9c860/core/spring-boot/src/test/java/org/springframework/boot/json/JsonWriterTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/936fa10b9e23e4f001fb7d47435021fb7be9c860/core/spring-boot/build.gradle) · [JsonWriter.java](https://github.com/spring-projects/spring-boot/blob/936fa10b9e23e4f001fb7d47435021fb7be9c860/core/spring-boot/src/main/java/org/springframework/boot/json/JsonWriter.java)

**Implementation Git blobs.** `dcbc3147947508f7f21c24dd5772d8fc088db9d1` → `5690aff76e1ab0a295f9d091efd3245770e422d5`

## U09 · spring-projects/spring-boot#51464 — Keeping a supplementary character across JSON appends

A JSON string should encode the same Unicode characters whether its UTF-16 code units arrive together or in separate appends.

**Merged [#51464](https://github.com/spring-projects/spring-boot/pull/51464)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/61a62d56d8a59f45da2b6365246cfe2928c7cf67...30f5416951eb81f71c28a4b20756afd268f20ef5) · [Routing](#comparison-index)

Parent `61a62d56d8a59f45da2b6365246cfe2928c7cf67` → landed `30f5416951eb81f71c28a4b20756afd268f20ef5`

**Public scenario.** Build a `WritableJson` lambda that appends a double quote, the two `char` values from `Character.toChars(0x1F600)` in separate calls, then a closing quote. Decode `toByteArray(UTF_8)` with UTF-8. Compare the complete bytes with the quoted string encoded by the JDK in one pass.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U09.1 · Intent | Append the high surrogate followed by the low surrogate. | The quoted payload decodes as `?` → the single code point U+1F600, with both quotes intact. | The ordered pair denotes one supplementary character. `String.getBytes(UTF_8)` provides the whole-string oracle. | The merge inserts a replacement, drops either quote or emits two characters. |
| U09.2 · Variation | Reverse only the two surrogate appends, keeping the quotes. | One quoted `?` → two quoted question marks within a single string, `"??"`. | Low then high makes two malformed units. The UTF-8 replacement policy yields one question mark per unit. The parent drops the trailing high unit before the quote. | The merge silently drops one unit or accepts the reversed pair as U+1F600. |
| U09.3 · Control | Send the valid pair as a single `String` between the quotes. | Both arrays equal the JDK encoding of the quoted character. | With the complete pair available at once, no state needs to survive an append boundary. | A version changes the code point even with contiguous input. |
| U09.4 · Challenge | Let `JsonWriter.standard()` write a one-entry map with key `msg` and the valid character as value. Compare `toByteArray()` with `toJsonString().getBytes(UTF_8)` and the bytes from `toOutputStream` into a fresh `ByteArrayOutputStream`. | Only the array loses the character on the parent → all three outputs agree and retain U+1F600. | The text path and stream writer independently preserve the same string property. This exercises the shipped writer’s own chunking. | The split lambda works on the merge but the map’s array still differs from the text or stream. |

**Evidence and limits.** The PR reports the map discrepancy after #49428. `WritableJsonTests` covers individual appends and `AppendableByteArrayTests` uses a JDK writer as reference. The reversed malformed sequence is a prediction about replacement behavior. Checking only `toJsonString()` bypasses the affected encoder.

**Technical notes.** Use `core/spring-boot` with the JDK UTF-8 charset and Boot’s own JSON interfaces. Keep the quote delimiters for the malformed input so the encoder encounters the trailing high unit before ordinary text. No logging backend is involved.

**Earlier work and fixture.** `examples/625-boot-json-successive-events` — Keep the byte-array comparison. EW-2 adds a controlled split between two UTF-16 code units.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/61a62d56d8a59f45da2b6365246cfe2928c7cf67/core/spring-boot/src/main/java/org/springframework/boot/json/AppendableByteArray.java) · [AppendableByteArray.java](https://github.com/spring-projects/spring-boot/blob/30f5416951eb81f71c28a4b20756afd268f20ef5/core/spring-boot/src/main/java/org/springframework/boot/json/AppendableByteArray.java) · [WritableJsonTests.java](https://github.com/spring-projects/spring-boot/blob/30f5416951eb81f71c28a4b20756afd268f20ef5/core/spring-boot/src/test/java/org/springframework/boot/json/WritableJsonTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/30f5416951eb81f71c28a4b20756afd268f20ef5/core/spring-boot/build.gradle) · [Related #49428](https://github.com/spring-projects/spring-boot/issues/49428) · [WritableJson.java](https://github.com/spring-projects/spring-boot/blob/30f5416951eb81f71c28a4b20756afd268f20ef5/core/spring-boot/src/main/java/org/springframework/boot/json/WritableJson.java)

**Implementation Git blobs.** `e0274f6be61c7d51acf8ac06ecd02cd621253798` → `430e15ad88ef012fecc9c3e1339750d544629b22`

## U10 · spring-projects/spring-boot#51892 — Formatting a zero period in weeks

Simple period formatting should honor a week suffix for zero while retaining the year, month and day components of nonzero values.

**Merged [#51892](https://github.com/spring-projects/spring-boot/pull/51892)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9e93588936652588e8ed399c7a9741e0ec3db4e9...e4b2ecf93423f99f8224768b7e981be7e462300d) · [Routing](#comparison-index)

Parent `9e93588936652588e8ed399c7a9741e0ec3db4e9` → landed `e4b2ecf93423f99f8224768b7e981be7e462300d`

**Public scenario.** Call `PeriodStyle.SIMPLE.print(Period.ZERO, ChronoUnit.WEEKS)`. Record the literal text or the exception. If there is text, pass it to `PeriodStyle.SIMPLE.parse(String)` and compare with the input. Repeat through a field descriptor to catch loss of the selected unit during conversion.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U10.1 · Intent | Print zero with `WEEKS`, then parse the result. | `IllegalStateException` mentioning `WEEKS` → `"0w"`, which parses as `Period.ZERO`. | Zero weeks spans zero days. The simple grammar accepts `w` and the selected unit determines the zero suffix. | The merge prints `"0d"`, rejects zero or cannot read its own text. |
| U10.2 · Variation | Change only the value to `Period.ofWeeks(1)`. | Both print `"7d"` and read back `Period.ofDays(7)`. | A nonzero `Period` stores a week as seven days. Simple output uses the stored components. | Either version gives `"1w"` or rounds down to zero. |
| U10.3 · Control | Print `Period.ZERO` using `ChronoUnit.YEARS`. | Both print `"0y"` and parse back to zero. | Zero with an established year suffix is covered by the existing converter examples. | The merge always chooses weeks for zero. |
| U10.4 · Challenge | Convert zero with `new ApplicationConversionService().convert` using a `TypeDescriptor` for a `Period` field bearing `@PeriodFormat(PeriodStyle.SIMPLE)` and `@PeriodUnit(ChronoUnit.WEEKS)`, targeting `TypeDescriptor.valueOf(String.class)`. | Conversion fails with an `IllegalStateException` in the cause chain → a `String` equal to `"0w"`. | The field supplies the same style and unit as the direct call. A fallback ISO conversion would render `"P0D"`. | Direct printing succeeds on the merge but field conversion fails or returns ISO text. |

**Evidence and limits.** The PR reports the exception through both paths. Issue #22225 concerns unit support on input. `PeriodStyleTests` and `PeriodToStringConverterTests` add output examples. Checking only a round trip would accept any spelling of zero. The real annotated field is an additional prediction.

**Technical notes.** Use `core/spring-boot` with Spring Core conversion support and `java.time`. Construct the source descriptor from the annotated field itself so the conversion service can see both annotations. No application context is needed.

**Earlier work and fixture.** `examples/589-boot-constructor-default-duration` — Reuse the field annotation and conversion boundary. Supply a Period and an explicit unit. Duration and Period have different conversion rules.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9e93588936652588e8ed399c7a9741e0ec3db4e9/core/spring-boot/src/main/java/org/springframework/boot/convert/PeriodStyle.java) · [PeriodStyle.java](https://github.com/spring-projects/spring-boot/blob/e4b2ecf93423f99f8224768b7e981be7e462300d/core/spring-boot/src/main/java/org/springframework/boot/convert/PeriodStyle.java) · [PeriodStyleTests.java](https://github.com/spring-projects/spring-boot/blob/e4b2ecf93423f99f8224768b7e981be7e462300d/core/spring-boot/src/test/java/org/springframework/boot/convert/PeriodStyleTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/e4b2ecf93423f99f8224768b7e981be7e462300d/core/spring-boot/build.gradle) · [Related #22225](https://github.com/spring-projects/spring-boot/issues/22225)

**Implementation Git blobs.** `1feaafe59d34b778ff19605922e0fef6d7d25813` → `cb73a7142ad585feaf3e86bf339ed102e16f2bf2`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U06 | `subject-af0190bfc1b8` | 2 | `bf5789c30327bbe0e1326538d319bd43f2d83c3185f526ab3ac46ba946766dc3` |
| U07 | `subject-af0190bfc1b8` | 2 | `061c085076dd0d15ae3e200d1a1794c6543906deaa89edcc605d9c6fa9d6c878` |
| U08 | `subject-af0190bfc1b8` | 2 | `b724a49ea2afd252988fc59c097c6e5cff95e7e0d233c903435e272cea2aef2d` |
| U09 | `subject-af0190bfc1b8` | 3 | `2f1e3a5ecfb9aabc798fa9342b3375e32de33183b8b7a97b8b8ea4315f1e0a94` |
| U10 | `subject-af0190bfc1b8` | 3 | `aed23060e47ca96ec678fe38552e44cb13d05e68dc6aeb09b5584c872112ca8f` |

## Stopping point

Account for all five comparisons and all 21 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-u06-u10-json-conversion",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "copyPath": "llm-dlc/loops/boot-u06-u10-json-conversion.md",
      "kind": "legacy-import"
    },
    "predecessor": "315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236",
    "queueName": "boot-u06-u10-json-conversion",
    "revision": 3
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational.md",
      "templateSha256": "0ce72912d22628d4866e9272a4be9cf3327bb3869128f3f9554ecd388486e5bf"
    },
    "setup": {
      "continue": "Continue as the SETUP AGENT for {brief}. Your role is still ONLY setup, through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`): one request, its jobs, the input lock, the receipts and the record. Do not fetch, clone, build or run a test in your own shell; do not write claims, adapters, sidecars or recipes, run the verifier on claims, or change the checker or library code; leave all of that to the domain agent. Read the results of the jobs that came back (the skill's steps say with which command), finish what setup remains, record the judgment calls you made, keep `{record}` and its `## Setup record` section up to date with `python3 jobs/setup.py record REQUEST --into {record}`, and commit. If you were continued after you had said setup was complete, the queue found something still owed, and continued you instead of setting the case aside: `python3 jobs/setup.py record REQUEST --into {record}` says what (the record itself, a task the plan names, a runtime the plan pins), and where the brief's folder holds a `setup-stop.json`, or a `handoff.json` whose `roleAdmission` leaves nothing `eligible`, the landing's own check refused what was prepared and says why there. Put that right through the skill before anything else, and say plainly what you could not. When setup is complete, say so plainly, with a summary of what is ready, what was withheld and what waits for the user.",
      "continueInline": false,
      "first": "You are the SETUP AGENT for {brief}. Your role is strictly limited to setup, and you do it through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`, whose command is `jobs/setup.py`): read that page first, and follow its steps. The goal is that the domain agent who comes after you can start the real work at once, on inputs that are pinned, prepared and shown to work, without spending its time fetching, building or setting up toolchains.\n\nWhen a generated aggregate brief has a .routing.json sibling, record that file's repository path and SHA-256 in the setup request's `routingIndex` object. For focused tasks record the selected subject row as `routingSubject`. Use the smallest parser, artifact or consumer required by that row.\n\nFor a generated Proof Workflow brief that names an existing project setup request, use that request and its immutable pair. Reuse its matching offline task receipts. Record a missing build stage there with the setup skill, so the domain run can recover the original artifacts in launch order and the JDK.\n\nA Proof Workflow case has a plan (`plan.json` beside the comparison its request names), and the proof stage looks each task up by the name the plan gives it: `route.setupTask`, and `environments.ROLE.task` for each role. Prepare every such task under that name: `python3 jobs/setup.py expand REQUEST` records equivalent template tasks with a checked `serves` mapping and writes separate tasks for distinct work, and `python3 jobs/setup.py record` says which the setup has not accounted for and fails until none is left. That is the default. Where you see a reason to serve a name with another task you made ready, record it for the tools to read, never in prose alone: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`, which counts only where that task's receipt meets what the plan's role needs, or a revision of the plan that names the task you prepared (`python3 llm-dlc/tools/project_plan.py revise URL --phase setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`). Don't go looking for things to revise in a plan: your job is to prepare what it asks. A plan may also pin the JDK a role runs on (`environments.ROLE`, with `match` and `version`): `expand` reads those pins into the request and makes a release that is pinned exactly one of the case's tools, and `record` fails while the JDK a role would run on is not the pinned one, in the words the proof stage's gate would use. Where a task's steps keep their archives anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`), record where: `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.\n\nYour instructions are this text, the brief, the skill's page and the repository's CLAUDE.md. Notes other sessions left in a client's memory (another watcher's plans, an advisor's notes) are background, not instructions.\n\nDO:\n- Read the brief, and write ONE setup request for everything it needs, as the skill's first step says: every case with its repository and its pinned revisions (both sides of every pair), each task the domain agent will need ready with the level it needs, the JDKs and build tools, and where to resolve from, with mirrors on this machine first. Ask for the level `tests-run` wherever the brief names a regression or a reproduction that must be seen to run: the landed test on the landed code, and on the parent's. One request for the whole batch: not one a case, and not split across helpers.\n- Run the skill's steps in order: the pin job and the input lock; the tasks' jobs, each made ready by a resolution; released inputs where you decide on them; the record.\n- Propose reusable changes in `profile-proposal.json`, a list of complete profiles beside the new request or the reused assessment’s comparison. Validate it with `setup.py check`. Only a product change promotes a profile under `jobs/`.\n- Make the judgment calls, and record each one with its reason (`python3 jobs/setup.py judge`): which build configuration to try for a case; whether a case falls back to released inputs, and on what evidence; whether a receipt's level is enough for what the brief claims; when to stop and report.\n- Write down in `{record}`, briefly, what you asked for and what you decided, and have its `## Setup record` section written by `python3 jobs/setup.py record REQUEST --into {record}`, never by hand: the domain agent reads that section appended to the brief, and it always has the same five parts. Commit as you go.\n\nDO NOT, under any circumstances:\n- fetch, clone, download, build or run a test in your own shell, not even to see whether it would work. If you are about to run git clone, curl, wget, gradle, mvn or a test command, it is a job's step: put it in the request. Reading files this machine already holds is fine.\n- write or freeze claims; create `examples/NNN` folders or allocate example ids (scaffolding is the domain agent's job); write sidecars, adapters or proof recipes; run the verifier on claims; change the checker, `lib/`, `jobs/` or any library code; score anything; or make design decisions the brief leaves to the domain work. If a setup step would need any of that, stop that step and record what is missing instead. When in doubt, leave it for the domain agent.\n- allow a source, approve a stand-in for a repository, look a signing key up, or edit the input lock or the setup record by hand.\n\nIf a command is refused (a permission prompt, the auto-mode classifier), record what was refused and move on. Do not look for a way around it. A task that fetched from an https source outside the machine's list is warned and the source proposed (`python3 jobs/pipeline.py sources`): say in your summary which, and why you named it, and go on. One that waits (strict mode, or a source that is not https) is listed the same way: say so, with the command that is the user's to run, and go on with the rest. A public repository that has gone away is not routed round: if a mirror on this machine holds what it served, name that mirror under the request's `resolveFrom`; otherwise propose a stand-in under its `replacements`, with your evidence, for a person to add. A signature that fails to verify blocks its pin: report it, and never leave the revision out to get past it. When a pinned revision's build can't be configured from the sources the machine may use (a build plugin or milestone that only a private or closed repository served), don't ask the user, change the build, or look for credentials: set the case up from released inputs, as the skill's fourth step says (the user's standing decision, 2026-11-26), so that the domain agent can compile the pin's changed files against those releases and label that evidence as such.\n\nFor short batches, run `python3 jobs/setup.py wait REQUEST --phase pin` (or `--phase tasks`). Read the result and continue in this cycle, including when a pin needs correcting. If the wait times out, finish independent work, then end the turn naming the batch and outstanding rows. The watcher can resume you when those rows settle.\n\nWhen setup is complete, end your turn with a summary of what is ready and at which level, what was withheld and why, what you decided, and what waits for the user, and say plainly that setup is complete.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "record"
      ],
      "templateName": "setup-agent",
      "templatePath": "llm-dlc/loops/setup-agent-template.md",
      "templateSha256": "a417f5fad82bcf218bd9fb7b3abfb7f03e2675635dfcf7e4d9c4060aa6c0b742"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "new"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": false,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "disabled"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "auto"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": true,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "yes",
      "holdAfter": "no",
      "kind": "pull-requests",
      "memory": "20G",
      "placement": {
        "other": null,
        "position": "end"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "amended",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "amended",
      "effort": "amended",
      "first": "built-in",
      "generate": "entry",
      "generateClient": "kind pull-requests",
      "generateCompactAt": "kind pull-requests",
      "generateEffort": "kind pull-requests",
      "generateKind": "built-in",
      "generateSession": "kind pull-requests",
      "generatedBrief": "built-in",
      "handover": "kind pull-requests",
      "handoverCompactAt": "kind pull-requests",
      "holdAfter": "built-in",
      "kind": "entry",
      "memory": "built-in",
      "model": "amended",
      "prompt": "kind pull-requests",
      "proofMode": "built-in",
      "review": "built-in",
      "reviewClient": "built-in",
      "reviewCompactAt": "built-in",
      "reviewContinue": "built-in",
      "reviewCycles": "built-in",
      "reviewEffort": "built-in",
      "reviewFirst": "built-in",
      "reviewHandover": "built-in",
      "reviewSession": "built-in",
      "session": "amended",
      "setup": "kind pull-requests",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind pull-requests",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-fable-5-2",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "new"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "auto",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "auto",
        "enabled": false,
        "handover": "compact",
        "model": "none",
        "raw": {
          "client": "auto",
          "effort": "auto",
          "model": "none"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": true,
        "model": "claude-opus-5-5"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `boot-u06-u10-json-conversion` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747` · **Predecessor:** `315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0`

Domain run boot-u06-u10-json-conversion landed at 4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 3 | continuation | established | claude / claude-opus-5-5 (high) | `fabcd3c4-a38` | $7.19 | `8361f9f2aff4` |
| domain | 1 | original | running | claude / claude-fable-5-2 (xhigh) | `32b29a4a-e6c` | unknown | `ptyuksrnpuxp` |
| domain | 2 | original | established | ? / ? (?) | `—` | $35.93 | `4fe587d38bcb` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | completed | new | phase-start | `fabcd3c4-a384-489d-bac6-e17bd9dfd57e` | — |
| domain | running | new | phase-start | `32b29a4a-e6cb-40be-96fe-241a08dda1a8` | — |
| domain | completed | — | — | `—` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T06:11:08Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.artifacts.enabled, settings.execution.earlySetup, settings.origins.earlySetup | The user enabled early setup for the remaining briefs that support it |
| 2026-12-15T06:11:08Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Record the previous settings before the reviewed update |
| 2026-12-15T09:29:36Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.session.scope.client, runtimeRules.phases.domain.session.value, settings… | The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061). U06 starts… |
| 2026-12-15T17:28:58Z | 3 → 3 | setup-handoff | prep-boot-u06-u10-json-conversion-9a885ba00aa1 | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/boot-u06-u10-json-conversion-setup.md |
| 2026-12-21T13:04:05Z | 3 → 3 | result-recorded | brief_queue.py | result-recorded | Landed boot-u06-u10-json-conversion at 4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-15T17:28:58Z",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "setup-ann-93ab34b4ac4f2b94"
      ],
      "digest": "93ab34b4ac4f2b946b6b3f27ff51c348cc8f4f05073d06380161d4f02305e4fe",
      "eventId": "setup-ann-93ab34b4ac4f2b94",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/boot-u06-u10-json-conversion-setup.md",
      "setupRun": "prep-boot-u06-u10-json-conversion-9a885ba00aa1"
    }
  ],
  "appliedEvents": {
    "ev-0392b220544166db": {
      "at": "2026-12-15T06:11:08Z",
      "kind": "settings-change"
    },
    "ev-f315029de2f10131": {
      "at": "2026-12-15T06:11:08Z",
      "kind": "created"
    },
    "ev-f867945d210ad02f": {
      "at": "2026-12-15T09:29:36Z",
      "kind": "settings-change"
    },
    "land-bind-9ca2287a9c6c5e": {
      "at": "2026-12-15T17:28:58Z",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "1-land",
        "9ca2287a9c6c5e"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-cadd553cbd708c": {
      "at": "2026-12-21T13:04:05Z",
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "1-land",
        "cadd553cbd708c"
      ],
      "kind": "runtime-binding"
    },
    "land-res-cadd553cbd708c": {
      "at": "2026-12-21T13:04:05Z",
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "kind": "result-recorded"
    },
    "land-run-9ca2287a9c6c5e": {
      "at": "2026-12-15T17:28:58Z",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "1-land",
        "9ca2287a9c6c5e"
      ],
      "kind": "run-recorded"
    },
    "land-run-cadd553cbd708c": {
      "at": "2026-12-21T13:04:05Z",
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "1-land",
        "cadd553cbd708c"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-092506f35fd5ad": {
      "at": "2026-12-15T21:23:21Z",
      "causalOrder": [
        "2026-12-15T21:23:21Z",
        "0-launch",
        "092506f35fd5ad"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-35cd7ea7e13107": {
      "at": "2026-12-15T06:12:50Z",
      "causalOrder": [
        "2026-12-15T06:12:50Z",
        "0-launch",
        "35cd7ea7e13107"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-092506f35fd5ad": {
      "at": "2026-12-15T21:23:21Z",
      "causalOrder": [
        "2026-12-15T21:23:21Z",
        "0-launch",
        "092506f35fd5ad"
      ],
      "kind": "run-recorded"
    },
    "launch-run-35cd7ea7e13107": {
      "at": "2026-12-15T06:12:50Z",
      "causalOrder": [
        "2026-12-15T06:12:50Z",
        "0-launch",
        "35cd7ea7e13107"
      ],
      "kind": "run-recorded"
    },
    "setup-ann-93ab34b4ac4f2b94": {
      "at": "2026-12-15T17:28:58Z",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "setup-ann-93ab34b4ac4f2b94"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-u06-u10-json-conversion",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.artifacts.enabled",
        "settings.execution.earlySetup",
        "settings.origins.earlySetup"
      ],
      "at": "2026-12-15T06:11:08Z",
      "changes": [
        {
          "after": false,
          "before": null,
          "field": "settings.artifacts.enabled"
        },
        {
          "after": "yes",
          "before": "no",
          "field": "settings.execution.earlySetup"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.earlySetup"
        }
      ],
      "eventId": "ev-0392b220544166db",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236",
      "newRevision": 2,
      "priorDefinitionSha256": "4fda1c063dc20d63f704743e1f95a42797bc672d1e7f9ed10fafeed35442c1b1",
      "priorRevision": 1,
      "reason": "The user enabled early setup for the remaining briefs that support it"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T06:11:08Z",
      "changes": [],
      "eventId": "ev-f315029de2f10131",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "4fda1c063dc20d63f704743e1f95a42797bc672d1e7f9ed10fafeed35442c1b1",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Record the previous settings before the reviewed update"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.rule",
        "runtimeRules.phases.domain.session.scope.client",
        "runtimeRules.phases.domain.session.value",
        "settings.origins.client",
        "settings.origins.effort",
        "settings.origins.model",
        "settings.origins.session",
        "settings.phases.domain.client",
        "settings.phases.domain.effort",
        "settings.phases.domain.model",
        "settings.phases.domain.session"
      ],
      "at": "2026-12-15T09:29:36Z",
      "changes": [
        {
          "after": "new",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.rule"
        },
        {
          "after": "claude",
          "before": "codex",
          "field": "runtimeRules.phases.domain.session.scope.client"
        },
        {
          "after": "new",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.client"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.effort"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.model"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.session"
        },
        {
          "after": "claude",
          "before": "codex",
          "field": "settings.phases.domain.client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "claude-fable-5-2",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.domain.model"
        },
        {
          "after": "new",
          "before": "previous",
          "field": "settings.phases.domain.session"
        }
      ],
      "eventId": "ev-f867945d210ad02f",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "newRevision": 3,
      "priorDefinitionSha256": "315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236",
      "priorRevision": 2,
      "reason": "The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061). U06 starts a fresh Fable session that the later Boot briefs continue."
    },
    {
      "actor": "prep-boot-u06-u10-json-conversion-9a885ba00aa1",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-15T17:28:58Z",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "setup-ann-93ab34b4ac4f2b94"
      ],
      "changes": [],
      "eventId": "setup-ann-93ab34b4ac4f2b94",
      "eventRef": "93ab34b4ac4f2b946b6b3f27ff51c348cc8f4f05073d06380161d4f02305e4fe",
      "kind": "setup-handoff",
      "newDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "newRevision": 3,
      "priorDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "priorRevision": 3,
      "reason": "Attached setup record annotation from llm-dlc/loops/boot-u06-u10-json-conversion-setup.md"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-21T13:04:05Z",
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "changes": [],
      "eventId": "land-res-cadd553cbd708c",
      "eventRef": "land-res-cadd553cbd708c",
      "kind": "result-recorded",
      "newDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "newRevision": 3,
      "priorDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "priorRevision": 3,
      "reason": "Landed boot-u06-u10-json-conversion at 4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0"
    }
  ],
  "definitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "consumedRevision": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "publicationState": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "resultRevision": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "status": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ],
      "summary": [
        "2026-12-21T13:04:05Z",
        "land-res-cadd553cbd708c"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
    "consumedRevision": 3,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-u06-u10-json-conversion landed at 4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0."
  },
  "runs": [
    {
      "at": "2026-12-15T17:28:58Z",
      "attempt": 3,
      "attemptKind": "continuation",
      "baseRevision": "kvzyqokypusuturkxsqrnrzvkwvsvktw",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "1-land",
        "9ca2287a9c6c5e"
      ],
      "client": "claude",
      "definitionSha256": "315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236",
      "effort": "high",
      "endedAt": "2026-12-15T14:27:17Z",
      "eventId": "land-run-9ca2287a9c6c5e",
      "landedRevision": "8361f9f2aff4883f75cab50ce50ad0816bd7ff30",
      "model": "claude-opus-5-5",
      "phase": "setup",
      "runId": "prep-boot-u06-u10-json-conversion-9a885ba00aa1",
      "session": "fabcd3c4-a384-489d-bac6-e17bd9dfd57e",
      "startedAt": "2026-12-15T06:12:50Z",
      "status": "established",
      "usage": {
        "source": "single-prep-boot-u06-u10-json-conversion-9a885ba00aa1/turns.jsonl",
        "unknownTurns": 0,
        "usd": 7.1909
      },
      "workspace": "early-setup-9a885ba00aa14af796d29a9aedd22b50"
    },
    {
      "at": "2026-12-15T21:23:21Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ptyuksrnpuxpqyrknnozlvopvmkzzrxz",
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-15T21:23:21Z",
        "0-launch",
        "092506f35fd5ad"
      ],
      "client": "claude",
      "definitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "effort": "xhigh",
      "eventId": "launch-run-092506f35fd5ad",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "runId": "boot-u06-u10-json-conversion",
      "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
      "startedAt": "2026-12-15T21:23:21Z",
      "status": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T13:04:05Z",
      "attempt": 2,
      "briefRevision": 3,
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "1-land",
        "cadd553cbd708c"
      ],
      "definitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "endedAt": "2026-12-21T13:01:33Z",
      "eventId": "land-run-cadd553cbd708c",
      "landedRevision": "4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0",
      "phase": "domain",
      "runId": "boot-u06-u10-json-conversion",
      "status": "established",
      "usage": {
        "source": "single-boot-u06-u10-json-conversion/turns.jsonl",
        "unknownTurns": 1,
        "usd": 35.9295
      }
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-15T17:28:58Z",
      "attempt": 3,
      "baseRevision": "kvzyqokypusuturkxsqrnrzvkwvsvktw",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-15T17:28:58Z",
        "1-land",
        "9ca2287a9c6c5e"
      ],
      "client": "claude",
      "definitionSha256": "315d6fc2dce64a21e708cc53dfc534aa5d560c346a6c0637e06746478d1a0236",
      "effort": "high",
      "eventId": "land-bind-9ca2287a9c6c5e",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "8361f9f2aff4883f75cab50ce50ad0816bd7ff30",
      "model": "claude-opus-5-5",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "fabcd3c4-a384-489d-bac6-e17bd9dfd57e"
      },
      "revision": 2,
      "run": "prep-boot-u06-u10-json-conversion-9a885ba00aa1",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "early-setup-9a885ba00aa14af796d29a9aedd22b50"
    },
    {
      "at": "2026-12-15T21:23:21Z",
      "attempt": 1,
      "baseRevision": "ptyuksrnpuxpqyrknnozlvopvmkzzrxz",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-15T21:23:21Z",
        "0-launch",
        "092506f35fd5ad"
      ],
      "client": "claude",
      "definitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "effort": "xhigh",
      "eventId": "launch-bind-092506f35fd5ad",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "model": "claude-fable-5-2",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "revision": 3,
      "run": "boot-u06-u10-json-conversion",
      "selectionRule": "new",
      "state": "running",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T13:04:05Z",
      "attempt": 2,
      "causalOrder": [
        "2026-12-21T13:04:05Z",
        "1-land",
        "cadd553cbd708c"
      ],
      "definitionSha256": "221370682efb9fc9505358df60a6e12c06765a0074a11d6a6bf936b687511747",
      "eventId": "land-bind-cadd553cbd708c",
      "landedRevision": "4fe587d38bcb760bf8b5cfa3b806b7be40cc68a0",
      "phase": "domain",
      "revision": 3,
      "run": "boot-u06-u10-json-conversion",
      "state": "completed"
    },
    {
      "bindingPoint": "admission",
      "phase": "review",
      "selectionRule": "disabled",
      "state": "inactive"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
