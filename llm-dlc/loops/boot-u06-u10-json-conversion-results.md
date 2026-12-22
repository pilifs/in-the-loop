> **Retired (2026-12-22, changes `lkvtvkxt` and `zqpnmsmw`):** this page names `brief_queue.py prove`, which is no longer in the repository. See [`llm-dlc/retired.md#assembly-line`](../retired.md#assembly-line) for what replaced it and the last commit that has it.

# Spring Boot U06–U10 · JSON values and period conversion

**All five merges did what the brief predicted, on every row. One registered problem is the same before and after its merge.** The callers ran 30 histories on both original revisions: the brief's 21 rows and nine that this run added and registered with them, before any measurement. All 60 observations matched the registered predictions, the predicted failures included. Twenty histories changed and ten stayed the same, six of them independent controls. Of the brief's 21 rows, twelve changed and nine stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U07.5 · A Unicode-escaped brace](#u07--a-quoted-brace-is-data) · `RC-ce6290b337` | `u007b` then `baz` | `u007b` then `baz` | Neither build decodes the escape to `{`. The defect is older than #52182, which neither caused nor repaired it. Upstream repaired it later, in [#52528](https://github.com/spring-projects/spring-boot/pull/52528). |

No question for the maintainers remains.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 30 rows on both sides. Three of the added rows cover a whole finite domain, each in one process a side: U06.5 (the 2,048 integers around 2⁵³), U09.7 (all 1,048,576 supplementary code points, in one pattern of four appends) and U10.6 (`Period.ZERO` under no unit and under each of the 16 `ChronoUnit` constants). A row about one input says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table has its unchanged control in row three. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## U06 · The space before a comma

[#52179 review](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/review.md) · `686fa06c0e1d` → `a6332d94a1f0` · [Plan](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/runtime.json)

Each row calls `parseList` on a new `BasicJsonParser` and records every element's class, value and `longValue()`. The caller also reads the same decimal digits with the JDK, without the parser, and compares.

| Row | Input | Parent | Landing |
|---|---|---|---|
| U06.1 | `[1 ,2]` | `Double(1.0)`, `Long(2)` | `Long(1)`, `Long(2)` |
| U06.2 | `[2 ,1]` | `Double(2.0)`, `Long(1)` | `Long(2)`, `Long(1)` |
| U06.3 · Control | `[1,2]` | `Long(1)`, `Long(2)` | `Long(1)`, `Long(2)` |
| U06.4 | `[9007199254740993 ,2]` | `Double`, `longValue()` 9007199254740992, then `Long(2)` | `Long(9007199254740993)`, then `Long(2)` |
| U06.5 · added | `[N ,2]` for each integer N from 2⁵³ − 1024 to 2⁵³ + 1023 | 2,048 `Double`, 512 of them not equal to N, the lowest 9007199254740993 | 2,048 `Long`, every one equal to N |

On the parent the small rows keep the right `longValue()` and differ in class alone, so a check of values would have passed them. U06.4 loses the low bit. U06.5 shows that this is the rule and not one literal: below 2⁵³ every integer survives the `Double`, above it only the even ones do, and the count is exactly the 512 odd integers past the edge. The second element was `Long(2)` in all 2,048 lists on both sides. The wrong class followed the slot before the space in U06.2, and not the value.

**Scope and reuse.** No earlier fixture or verdict was reused: the brief found no parser fixture for this question. `Recorder.java` is new here and byte-identical in U06 to U09 (EW-1 and EW-2). Outside the evidence: the Jackson and Gson parsers, other whitespace than one space before a comma, map values, and integers other than those asked.

## U07 · A quoted brace is data

[#52182 review](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/review.md) · `14793c32c8e1` → `ff4b7a2f6004` · [Plan](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/runs/20261221-120827-boot-u06-u10-json-co-u07-9a1003c9/runtime.json) · [Notes on U07.5](../../verification/projects/spring-projects/spring-boot/52182/14793c32c8e17333b38dbc52b751054ed1ad0951-ff4b7a2f6004207d08693c8115dacb47a9e1f758/evidence-notes.md)

Each row uses a new `BasicJsonParser` and records the size and every string with its length. The two escaped inputs get their one backslash at run time, so the Java compiler never sees an escape, and the caller records the input's length and where the backslash is.

| Row | Input | Parent | Landing |
|---|---|---|---|
| U07.1 | `["{","baz"]` | One string of seven characters, `{","baz` | `{` then `baz` |
| U07.2 | `["baz","{"]` | `baz` then `{` | `baz` then `{` |
| U07.3 · Control | `["x","baz"]` | `x` then `baz` | `x` then `baz` |
| U07.4 | `parseMap` of `{"a":"}","b":{"c":"d","e":"f"}}` | Outer names `a, b, e`. `b` holds `c` alone. The outer `e` is the three characters `f"}` | Outer names `a, b`. `a` is `}`. `b` holds `c=d` then `e=f` |
| U07.5 · Remaining defect | `["\u007b","baz"]`, 16 characters | `u007b` then `baz` | `u007b` then `baz` |
| U07.6 · added | `["a\"{","baz"]`, 14 characters | One string of nine characters, `a"{","baz` | `a"{` then `baz` |

U07.6 asks what the new quote tracking does with a quote that is escaped: a tracker that flipped on every quote character would count the brace after it as structure again. It does not. U07.5 is the row the brief registered as a remaining defect, and both builds gave exactly what it predicted: the backslash is dropped and the letter and four digits are kept as text.

**The finding, investigated once.** JSON reads the escape as the brace ([RFC 8259, section 7](https://www.rfc-editor.org/rfc/rfc8259#section-7)), and Python's reader returns `{` then `baz` for the same 16 characters. The class documentation says the parser has limitations with respect to the specification, which is the strongest reading against calling this a defect. The maintainers settled it: [#52528](https://github.com/spring-projects/spring-boot/pull/52528), merged on 2 November 2026 with the label `type: bug`, decodes the remaining escapes. That later revision was not run here and settles nothing about these two pins. The assessment is prepared as *pre-existing, repaired upstream, link only*, with nothing to report upstream ([what waits](#what-waits-for-the-watcher-or-the-user)).

**Scope and reuse.** The caller follows the shape of [case B06 of spring-03-boot](../../verification/projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/public/caller/PublicCaller.java), registered at `4f823df0b5d5`: an explicit parser and a backslash made at run time. No observation or verdict of it was reused. Its parent holds the same `BasicJsonParser.java` blob as this landing (`f9a809d50e7f`), at a later revision, which the brief rules out as evidence here. Outside the evidence: brackets inside strings, deeper nesting, and escapes other than the two asked.

## U08 · The path after an empty key

[#52843 review](../../verification/projects/spring-projects/spring-boot/52843/e3f7b5b6192dd66b724a2b1149aadb0595229de7-936fa10b9e23e4f001fb7d47435021fb7be9c860/review.md) · `e3f7b5b6192d` → `936fa10b9e23` · [Plan](../../verification/projects/spring-projects/spring-boot/52843/e3f7b5b6192dd66b724a2b1149aadb0595229de7-936fa10b9e23e4f001fb7d47435021fb7be9c860/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52843/e3f7b5b6192dd66b724a2b1149aadb0595229de7-936fa10b9e23e4f001fb7d47435021fb7be9c860/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52843/e3f7b5b6192dd66b724a2b1149aadb0595229de7-936fa10b9e23e4f001fb7d47435021fb7be9c860/runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52843/e3f7b5b6192dd66b724a2b1149aadb0595229de7-936fa10b9e23e4f001fb7d47435021fb7be9c860/runs/20261221-120827-boot-u06-u10-json-co-u08-d612530e/runtime.json)

Each row builds a new `JsonWriter` over `LinkedHashMap`s with `members.add()` and a name processor that records the path of every `city`, renames an empty key to `label` and renames exactly `payload.city` to `town`. The emitted text is compared as text and is never read back through a parser.

| Row | Written map | Parent: paths seen, then text | Landing: paths seen, then text |
|---|---|---|---|
| U08.1 | `payload` holds the empty key, then `city` | `city` · `{"payload":{"label":"first","city":"Lyon"}}` | `payload.city` · `{"payload":{"label":"first","town":"Lyon"}}` |
| U08.2 | The same two members reversed | `payload.city` · `{"payload":{"town":"Lyon","label":"first"}}` | The same |
| U08.3 · Control | `label` in place of the empty key | `payload.city` · `{"payload":{"label":"first","town":"Lyon"}}` | The same |
| U08.4 | U08.1 with a root `city` of `Nice` after it | `city, city` · inner `city` kept, `"city":"Nice"` | `payload.city, city` · inner `town`, `"city":"Nice"` |
| U08.5 · added | `payload` holds the empty key, then `note`. A path filter removes `payload.note` | Filter asked about `payload, payload, note` · the note is written | Filter asked about `payload, payload, payload.note` · the note is left out |
| U08.6 · added | U08.1 one level down, under `outer` | `outer.city` · nothing renamed | `outer.payload.city` · nothing renamed |

In U08.4 only the inner field meets the rename rule, and on the landing only it is renamed. U08.5 ties the name-processor rows to what the pull request reports, a path filter. U08.6 tells two explanations of the parent apart: at depth one, losing one level and falling back to the root give the same path. One level deeper the parent reports `outer.city`, so it loses exactly one level.

**Scope and reuse.** The ordered pair writer of [`examples/627-boot-json-named-pairs`](../../examples/627-boot-json-named-pairs/caller/PublicCaller.java), as of `6b3d80f838e6`, is kept: `LinkedHashMap` members written through `JsonWriter.of` and compared in order. Its Jackson read-back is not kept (EW-2). No observation or verdict of that example was reused. Outside the evidence: arrays between the maps, value processors, and several empty keys in one map.

## U09 · A surrogate pair split across appends

[#51464 review](../../verification/projects/spring-projects/spring-boot/51464/61a62d56d8a59f45da2b6365246cfe2928c7cf67-30f5416951eb81f71c28a4b20756afd268f20ef5/review.md) · `61a62d56d8a5` → `30f5416951eb` · [Plan](../../verification/projects/spring-projects/spring-boot/51464/61a62d56d8a59f45da2b6365246cfe2928c7cf67-30f5416951eb81f71c28a4b20756afd268f20ef5/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/51464/61a62d56d8a59f45da2b6365246cfe2928c7cf67-30f5416951eb81f71c28a4b20756afd268f20ef5/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/51464/61a62d56d8a59f45da2b6365246cfe2928c7cf67-30f5416951eb81f71c28a4b20756afd268f20ef5/runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/51464/61a62d56d8a59f45da2b6365246cfe2928c7cf67-30f5416951eb81f71c28a4b20756afd268f20ef5/runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/runtime.json)

Each row builds a new `WritableJson` lambda and takes `toByteArray(UTF_8)`. The reference is the JDK's `String.getBytes(UTF_8)` of the same UTF-16 units in one string. Bytes are in hex: `22` is the quote and `3F` the question mark.

| Row | Appends, in order | Parent | Landing | JDK |
|---|---|---|---|---|
| U09.1 | Quote, high, low, quote | `22 3F 22` | `22 F0 9F 98 80 22` | `22 F0 9F 98 80 22` |
| U09.2 | Quote, low, high, quote | `22 3F 22` | `22 3F 3F 22` | `22 3F 3F 22` |
| U09.3 · Control | Quote, the pair as one `String`, quote | `22 F0 9F 98 80 22` | `22 F0 9F 98 80 22` | `22 F0 9F 98 80 22` |
| U09.4 | `JsonWriter.standard()` writes a map with the key `msg` and U+1F600 as its value | `toByteArray()` has 11 bytes with `3F` for the character. The text and the stream have 14 | All three have the same 14 bytes | 14 bytes |
| U09.5 · added | Quote, high, and nothing more | `22` | `22 3F` | `22 3F` |
| U09.6 · added | Two writables in turn on one thread: quote and high, then low and quote | `22`, then `3F 22` | `22 3F`, then `3F 22` | `22 3F`, then `3F 22` |
| U09.7 · added | Quote, high, low, quote for every code point from U+10000 to U+10FFFF | 0 of 1,048,576 equal the JDK's. Every one is `22 3F 22` | 1,048,576 of 1,048,576 equal | — |

The parent drops a high surrogate that ends an append and writes a question mark for the low one that follows. U09.5 asks whether a unit held back for a partner is written when the input ends: on the landing it is. U09.6 asks whether a held unit can leak into the next call on the same thread, where the module keeps one encoder: it cannot, and the second array holds no U+1F600 on either side. U09.7 shows that U+1F600 was not a lucky pair.

**Scope and reuse.** The byte-array comparison of [`examples/625-boot-json-successive-events`](../../examples/625-boot-json-successive-events/caller/PublicCaller.java), as of `34da303ab808`, is kept, with its successive encodes on one thread (U09.6). The controlled split between two UTF-16 units is new (EW-2). No observation or verdict of that example was reused. Outside the evidence: other charsets, appends that cross a buffer expansion, concurrent use, and any pattern of appends other than the four of U09.7.

## U10 · Zero in weeks

[#51892 review](../../verification/projects/spring-projects/spring-boot/51892/9e93588936652588e8ed399c7a9741e0ec3db4e9-e4b2ecf93423f99f8224768b7e981be7e462300d/review.md) · `9e9358893665` → `e4b2ecf93423` · [Plan](../../verification/projects/spring-projects/spring-boot/51892/9e93588936652588e8ed399c7a9741e0ec3db4e9-e4b2ecf93423f99f8224768b7e981be7e462300d/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/51892/9e93588936652588e8ed399c7a9741e0ec3db4e9-e4b2ecf93423f99f8224768b7e981be7e462300d/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/51892/9e93588936652588e8ed399c7a9741e0ec3db4e9-e4b2ecf93423f99f8224768b7e981be7e462300d/runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/51892/9e93588936652588e8ed399c7a9741e0ec3db4e9-e4b2ecf93423f99f8224768b7e981be7e462300d/runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/runtime.json)

The first three rows call `PeriodStyle.SIMPLE.print` and read any text back with `PeriodStyle.SIMPLE.parse`. Rows four and five call `new ApplicationConversionService().convert` with the descriptor of a real `Period` field that carries `@PeriodFormat(PeriodStyle.SIMPLE)` and `@PeriodUnit(ChronoUnit.WEEKS)`, and the caller checks first that the descriptor shows both annotations.

| Row | Call | Parent | Landing |
|---|---|---|---|
| U10.1 | Print `Period.ZERO` in `WEEKS` | `IllegalStateException`, "intValue cannot be extracted from WEEKS", no cause. The same style then printed zero in `DAYS` as `0d` | `0w`, which reads back as `P0D`, equal to the input |
| U10.2 | Print `Period.ofWeeks(1)` in `WEEKS` | `7d`, reads back as `P7D` | `7d`, reads back as `P7D` |
| U10.3 · Control | Print `Period.ZERO` in `YEARS` | `0y`, reads back as `P0D` | `0y`, reads back as `P0D` |
| U10.4 | Convert `Period.ZERO` through the annotated field | `ConversionFailedException` with an `IllegalStateException` in its cause chain | The `String` `0w` |
| U10.5 · added Control | Convert `Period.ofDays(3)` through the same field | The `String` `3d` | The `String` `3d` |
| U10.6 · added | Print `Period.ZERO` under no unit and under each of the 16 `ChronoUnit` constants | `0d` for none and `DAYS`, `0m`, `0y`, `IllegalStateException` for `WEEKS`, `IllegalArgumentException` for the other twelve | The same, with `0w` for `WEEKS`. Five print and twelve are refused |

U10.5 is the control of U10.4: the field path returns the simple text `3d` and not the ISO text `P3D` on both builds, so the parent's failure in U10.4 is the zero and not a descriptor that lost its annotations. U10.6 shows that the repair did not start to accept units the style does not know and did not print every zero in weeks. Every text printed in U10.6 read back as zero.

**Scope and reuse.** The annotated member and conversion boundary of [`examples/589-boot-constructor-default-duration`](../../examples/589-boot-constructor-default-duration/caller/PublicCaller.java), as of `a2597cc1379d`, is kept, with a `Period` field, an explicit unit and the conversion service called directly in place of a bound `Duration`. No observation or verdict of that example was reused. Outside the evidence: parsing with a unit, the ISO style, binding through an application context, and nonzero periods other than the two asked.

## Inputs, attempts and limits

[Commission](boot-u06-u10-json-conversion.md) · [Ordered comparisons](../../verification/project-submissions/8c8072384c673b3987d2893999c54e4d063244460dc0549eaf6f46c816c65631/62b9445c0336480d84695d9b7aff0eedccec1bb429639111a7092520b87e8297.json) · [Setup](../../verification/setups/boot-u06-u10-json-conversion/setup-record.md) · [Input lock](../../verification/setups/boot-u06-u10-json-conversion/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u06-u10-json-conversion/observations.manifest.json) · [Job history](../../verification/batches/boot-u06-u10-json-conversion-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. Each landing is a merge commit one first-parent step after the supplied parent. Both trees matched the input lock in every case. Setup had already made all five `landed-tests` tasks ready, on 15 December, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d89` supplied the build JDK and the conditional buildSrc rule. The wrapper chose Gradle 9.8.1 for U06 and U07, 9.9.2 for U08 and 9.7.0 for U09 and U10. U06 and U07 resolved the Spring Framework 7.0.10 snapshot of 16 October 2026 (`spring-core 7.0.10-20261016.104357-125`) with Reactor and Micrometer snapshots, as setup recorded. U08 used released Framework 7.0.11 and U09 and U10 released 7.0.9. Within each pair the 33 external entries are the same bytes in the same order. Historical CI could have resolved other snapshot bytes.

| Case | Setup tests passed on parent | On landing | Landed tests transplanted onto parent, failures | Launch entries per side | Changed class files in the archive |
|---|---:|---:|---:|---:|---:|
| U06 | 98 | 116 | 6 | 34 | 1 |
| U07 | 116 | 128 | 4 | 34 | 3 |
| U08 | 87 | 88 | 1 | 34 | 3 |
| U09 | 19 | 23 | 4 | 34 | 1 |
| U10 | 37 | 39 | 3 | 34 | 4 |
| **Total** | **357** | **394** | **18** | **170** | **12** |

The 18 transplant failures show what the upstream regressions distinguish on the old code. Of 4,622 corresponding members across the five archive pairs, 12 changed, all class files of the changed sources, and none was added or removed. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `94c1a335194c` precede measurement. Each job rebuilt both pinned archives offline from the readiness bundle, compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new Eclipse Temurin 25.0.5+8-LTS JVM for each row and side with a 256 MB heap. Within a row only the registered history kept state.

| Case | Observation job | Collected receipt SHA-256 | Wall time |
|---|---|---|---:|
| U06 | `20261221-120827-boot-u06-u10-json-co-u06-a631aea7` | `63ed73d3f05ba0b3a1135035dcf75518634132afea0e4b4d250c4d0e1004f63b` | 4 m 54 s |
| U07 | `20261221-120827-boot-u06-u10-json-co-u07-9a1003c9` | `2c770a257ae8bcaf9d76f81be89b7fad4e4e463fc9d49a3628cff57eec1154e5` | 4 m 54 s |
| U08 | `20261221-120827-boot-u06-u10-json-co-u08-d612530e` | `1008debc9d281d680b2012656b99c7b7491d495e6e35d9f7dc8f338fb825c1dd` | 4 m 53 s |
| U09 | `20261221-120827-boot-u06-u10-json-co-u09-f4df20fc` | `b2ed0c88a1754fa2dc8e52d48c6f065e78acbdb19c3278a3397bcb195e490cfb` | 4 m 50 s |
| U10 | `20261221-120827-boot-u06-u10-json-co-u10-199908fd` | `dc154490b9ebc7f37a2739fbcf3e734e3e59f09c291e15c4b77ca78e2669c2f7` | 4 m 43 s |

All five jobs passed on their first attempt, and the watcher collected them in `a4139604c4d9`.

### What the shared revisions establish

- U06's landing is an ancestor of U07's parent, three commits earlier, and both hold the `BasicJsonParser.java` blob `764793ea40bb`. U07's parent therefore already trims at the comma, and its rows carry no space before one.
- U07's landing holds the blob `f9a809d50e7f`, which the parent of the later #52528 also holds. That comparison is case B06 of spring-03-boot. Nothing of it is used as evidence here.

### Checks on the evidence

- **Every side against its prediction.** The 60 outcomes in the five staged reviews were compared, by a script and not by eye, with the 60 values registered in the plans. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** The 340 ordered launch entries of the five jobs (34 a side) have the digests the setup handoff recorded, the ten rebuilt Spring Boot archives included. Each provider class was loaded from the pinned archive at launch position 0, and in U10 `TypeDescriptor` from `spring-core` at position 7.
- **An independent recomputation.** Python's JSON reader agreed with the landing on the three spaced lists of U06 (integers, with 9007199254740993 exact) and on U07.1 to U07.4 and U07.6. For U07.5 it gave `{` then `baz`, which neither build does. Integer arithmetic gave 1,536 exact and 512 inexact values in the U06.5 window, with 9007199254740993 the lowest inexact. Python's UTF-8 encoder gave the landing's bytes for the pair and for the 14-byte map, and one question mark for each unpaired unit.
- **Staging again.** Staging the five reviews a second time, after a later commit on this line, gave the same `review.md` and `review.json` digests for four of them. U07's changed in one way, as intended: the review gained its link to the evidence notes and their digest.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. The changed code sits behind what the strict checker has no models for on this route: a `CharsetEncoder` (U09), `java.time.Period` and patterns compiled in a static initializer (U10), and string tokenizing through `StringBuilder` with a stream of lambdas (U06 and U07). A proof under stand-ins for those would be a proof about the stand-ins. The three sweeps do the part of that work that is finite: each covers its whole named domain on the original bytes. A reader who wants a universal claim, for instance *every list of integers parses to the same values with and without a space before each comma*, would need a checked model of the tokenizer, and that is not built.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `a4139604c4d9` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U06 | `6e4514a1cad6b6b59ecc993f040c84508fbafe914420400f04e239740c5195b5` | `4819f6ad14000d1f65f331d28e6ae084384b6b6782dc9b790415f202cc556e69` |
| U07 | `29f5983237a51c5c9f70391da848d8439c09196dcd5f29983b4841f5deb05fff` | `c4a8b7f5eccdaec17bcbd45257c5dd8c88f480f5e0cedffcdd972473d4b5ee89` |
| U08 | `4e377f981bb6518a611e6a192e41ff23d7d5441b47580d3602da74f4e0465416` | `b9a446b38c0f9adf7a6b76d9931fc6dbff71a98775daac9e92df882f6f327ef4` |
| U09 | `84c7626f38fd00e87b4da8f00da576b02891f95947c720c43a04f2ee8f1e5845` | `2bb66eee39e7963448470bf8a6a8e6a30638c6771624a928aeb9477679c8b8fd` |
| U10 | `87737431d4c86f92750b6e8724a38b577234ff5ee96447094034cd07e7641628` | `0e0d94fe7bbd42cebf942980a46d90a1109143d6a174e116bb1b941bb7664496` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/8c8072384c673b3987d2893999c54e4d063244460dc0549eaf6f46c816c65631/62b9445c0336480d84695d9b7aff0eedccec1bb429639111a7092520b87e8297.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line, and maintenance then publishes the five reviews.
- **The U07.5 assessment.** One investigation pass was made for `RC-ce6290b337`, the only triggered candidate. Its preview validated against the prepared case: reviewed, a breach of the JSON string rule on a public API, demonstrated on both pins, pre-existing, repaired upstream (fix merged), action link-only. The frozen request is `~/.cache/in-the-loop/u06-u10/confirmation/preview-20261221T124116Z/request.json`. Recording it changes the canonical line and is done from integration after this evidence lands: `python3 llm-dlc/tools/review_candidates.py record FILE`. No issue was drafted and none is needed.
- **A check nobody ran.** The U07.5 witness on `a8113be3b9b1`, the landing of #52528, would move that assessment from *fix merged* to *verified fixed*. It belongs to a successor assessment of that later pair, outside these five comparisons.
- **Scratch.** The allocation `1e2ab72cbd903430de8e2597b7d85f7d` under `/srv/in-the-loop/proof-data/scratch/boot-u06-u10-json-conversion/` is reviewed and not released. It holds the scripts that registered these five comparisons through the library. Under `as-briefed`, `brief_queue.py prove` called from a run would also have put an entry a pull request on the watcher's queue, which this run had no use for, so the queue holds no entry for these five. The next brief of this shape can start from the scripts. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 21 rows of the brief, and for the nine rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt, and for three added rows an exhaustive sweep of a named finite domain. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. U07.5 matched the prediction of a problem on both sides and is investigated. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, other JDKs, other parsers or untested inputs. The later repair of Unicode escapes (#52528) and every other change after the five landings stay outside these comparisons.
