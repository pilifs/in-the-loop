# Spring Boot U01–U05 · ZIP directories, offsets and comments

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Can a caller read the same file through a nested view, after adding a prefix or suffix, or when the comment resembles a ZIP record? Check the returned name, the exact comment and what the reader can still find after the first call.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U01** | [#52253](https://github.com/spring-projects/spring-boot/pull/52253) | Look up a file relative to a UTF-8 directory |
| **U02** | [#52299](https://github.com/spring-projects/spring-boot/pull/52299) | Check an entry prefix before reading the name |
| **U03** | [#52298](https://github.com/spring-projects/spring-boot/pull/52298) | Read the archive comment after a file prefix |
| **U04** | [#52254](https://github.com/spring-projects/spring-boot/pull/52254) | Preserve ZIP directory order with trailing data |
| **U05** | [#52255](https://github.com/spring-projects/spring-boot/pull/52255) | Read a ZIP whose short comment resembles the directory marker |

## Setup and shared fixtures

Use the loader module and a small archive writer. Record each entry’s physical name, relative name, position and uncompressed length as it is written. Keep the exact archive and its digest for each history.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1 and EW-2.** Share one JDK ZIP writer for U01–U05. First close the ordinary archive. Apply optional outer bytes only afterwards. U01–U04 use the same `ZipContent` lookup adapter. U05 supplies a distinct comment fixture. Each row opens a fresh archive so an earlier lookup cannot warm the name cache.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U01 · spring-projects/spring-boot#52253 — Look up a file relative to a UTF-8 directory

A nested directory should expose the whole file name relative to that directory through both indexed and named access.

**Merged [#52253](https://github.com/spring-projects/spring-boot/pull/52253)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/f1bbcc46885e5355368e45b8786538004328d666...686fa06c0e1d285a87dc13c8669f04b1fb7716f3) · [Routing](#comparison-index)

Parent `f1bbcc46885e5355368e45b8786538004328d666` → landed `686fa06c0e1d285a87dc13c8669f04b1fb7716f3`

**Public scenario.** Write the explicit directory `specialë/` and then `specialë/9.dat` with one data byte. Open `ZipContent.open(path, "specialë/")`. Record `size()`, `getEntry(0).getName()` and whether `getEntry("9.dat")` finds an entry of uncompressed size one.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U01.1 · Intent | Read both ways under `specialë/`. | One entry named `/9.dat` and a null relative lookup → one named `9.dat` and a one-byte match. | Removing the directory string, including its slash, from the JDK `ZipFile` name leaves exactly `9.dat`. | The merge retains a slash or fails the named lookup despite a correct indexed name. |
| U01.2 · Variation | Change only the basename to `a.dat`, using it for both writing and lookup. | One `/a.dat` with a miss → one `a.dat` with a one-byte match. | A different initial letter does not alter the ten UTF-8 bytes occupied by the directory. | The merge finds `9.dat` in the original but loses `a.dat` here. |
| U01.3 · Control | Replace `specialë/` throughout with `speciale/`. | Both expose one `9.dat` and find it by name with size one. | The ASCII directory consumes nine bytes and nine Java characters. | Either view exposes the full path or drops the leading digit. |
| U01.4 · Challenge | Convert the original indexed entry with `as(name -> new ZipEntry(name))` and read its name and size. | `/9.dat` of size one → `9.dat` of size one. | The public adapter supplies the virtual name while retaining the JDK entry's measured data size. | Conversion on the merge restores the directory prefix, changes the name or loses the size. |

**Evidence and limits.** The PR reports the stray slash and lookup miss. The regression checks the indexed name and lookup with three multibyte directories. The adapter result is a prediction. Counting the files alone would pass on the parent.

**Technical notes.** `loader/spring-boot-loader`, `org.springframework.boot.loader.zip.ZipContent`. Use a closed UTF-8 `ZipOutputStream` fixture at a fresh temporary path. Keep the directory entry explicit so a missing directory cannot explain the result.

**Earlier work and fixture.** `examples/629-boot-nested-jar-stream-cursor` — EW-1 and EW-2 add the multibyte directory and two ways of selecting the same entry to the one-file archive.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/f1bbcc46885e5355368e45b8786538004328d666/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/686fa06c0e1d285a87dc13c8669f04b1fb7716f3/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/686fa06c0e1d285a87dc13c8669f04b1fb7716f3/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/686fa06c0e1d285a87dc13c8669f04b1fb7716f3/loader/spring-boot-loader/build.gradle)

**Implementation Git blobs.** `e894d24740976c10f31562499e749030a23e08af` → `d73352ec96b2c3656709b22a617f518fd6ce0eee`

## U02 · spring-projects/spring-boot#52299 — Check an entry prefix before reading the name

An entry in a nested directory should answer a prefix query using the relative name on the first call and on subsequent calls.

**Merged [#52299](https://github.com/spring-projects/spring-boot/pull/52299)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/1ddecc2ae6b619886f44021a713df4e568d61dfe...b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c) · [Routing](#comparison-index)

Parent `1ddecc2ae6b619886f44021a713df4e568d61dfe` → landed `b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c`

**Public scenario.** Write `d/` followed by `d/9.dat`. On a fresh `ZipContent.open(path, "d/")` obtain `getEntry(0)` once. Call `hasNameStartingWith("9.dat")`, then `getName()`, then repeat the predicate on the same entry. Keep the entry unformatted until all observations are complete.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U02.1 · Intent | Query, read the name, query again. | `false, 9.dat, true` → `true, 9.dat, true`. | The visible name begins with itself, and reading a name does not rename a file. | The merged first answer disagrees with `"9.dat".startsWith("9.dat")` or differs from the second. |
| U02.2 · Variation | Reverse only the first two operations on a fresh entry, reading its name before both queries. | Both return `9.dat, true, true`. | The same filename and prefix define the same comparison after materialization. | Reading the name first still gives a false answer on either revision. |
| U02.3 · Control | Open the outer view with `ZipContent.open(path)` and check entry 1 against `d/` before and after `getName()`. | Both give `true, d/9.dat, true`. | The second central directory record carries the full path in the outer archive. | Either outer view strips the directory or rejects the prefix. |
| U02.4 · Challenge | In the nested view use the physical prefix `d/` for both original queries. | `true, 9.dat, false` → `false, 9.dat, false`. | `"9.dat".startsWith("d/")` is false, so accepting both relative and physical prefixes would be wrong. | The merge accepts `d/` on either call. |

**Evidence and limits.** The reporter gives the exact first-call reversal. The landed test checks the initial positive predicate and name. The negative predicate is deduced from the visible relative name. Assertions that inspect the name first hide the original difference.

**Technical notes.** `loader/spring-boot-loader`. Use JDK `ZipOutputStream` and a fresh temporary path. Reopen the file for each history so a prior access cannot populate the next entry's name.

**Earlier work and fixture.** `examples/630-boot-nested-resource-urls` — Keep the relative lookup fixture. EW-1 and EW-2 add a name-cache history with the same entry before and after materialization.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/1ddecc2ae6b619886f44021a713df4e568d61dfe/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/b6f10bcb78056d3e7e821acdc5eff9ed8a9ce09c/loader/spring-boot-loader/build.gradle)

**Implementation Git blobs.** `6080b2b1905d8862a7a1ac10628b551efe40cac2` → `c6b65e6e0454826a88f33b4b8c527f882133b48e`

## U03 · spring-projects/spring-boot#52298 — Read the archive comment after a file prefix

Reading a ZIP comment should return the same text when extra bytes precede the archive.

**Merged [#52298](https://github.com/spring-projects/spring-boot/pull/52298)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e0b90288665c06d4bead5624c61a32c2fa495895...0ca82d92a8be36c463f562d0739e5fa8952cf7bc) · [Routing](#comparison-index)

Parent `e0b90288665c06d4bead5624c61a32c2fa495895` → landed `0ca82d92a8be36c463f562d0739e5fa8952cf7bc`

**Public scenario.** Close a `ZipOutputStream` containing the archive comment `prefixed` and one byte in `1.dat`. Prepend the ASCII text `0123456789` to the finished archive without changing its records. Open the result with `ZipContent.open(path)`. Record `getComment()` or the exception and cause, then look up `1.dat` on that same open receiver even after a failed read.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U03.1 · Intent | Read the comment and look up the entry with the ten-byte prefix. | `UncheckedIOException` caused by `EOFException` → `prefixed`. Both find the one-byte entry. | `ZipFile.getComment()` on the same file and the original writer agree on the comment. | The merged read throws, returns partial text or leaves the entry unreadable. |
| U03.2 · Variation | Shorten only the prefix to the single ASCII character `0`. | The same EOF failure → `prefixed`, with the entry still present on both. | Even one excess byte moves a full-length read beyond the end of the file when the comment is last. | The parent returns the complete text or the merge drops its first character. |
| U03.3 · Control | Write the original archive without a prefix. | Both return `prefixed` and find the one-byte entry. | The writer put the comment at the end of precisely these bytes. | Either revision loses the comment on an ordinary archive. |
| U03.4 · Challenge | With the ten-byte prefix, change only the comment to `éZ`. Compare to JDK `ZipFile`, then check the entry size. | EOF failure → exact `éZ`, with size one on both. | The UTF-8 comment occupies three bytes for two characters and the JDK reader supplies an independent decoding. | The merge truncates or replaces a character while returning the right entry. |

**Evidence and limits.** The PR reports an EOF failure and successful JDK read. Its test exercises an ASCII prefix and comment. The one-byte prefix, non-ASCII text and post-failure lookup are predictions. Opening the file successfully leaves the comment unread.

**Technical notes.** `loader/spring-boot-loader`. Use a byte-array output stream for the ordinary UTF-8 ZIP, then write prefix and finished ZIP to a temporary path. Only the file reader sees the prefix.

**Earlier work and fixture.** `examples/629-boot-nested-jar-stream-cursor` — Reuse the short archive. EW-1 and EW-2 add a prefix outside the completed records and a separate comment read.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e0b90288665c06d4bead5624c61a32c2fa495895/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/0ca82d92a8be36c463f562d0739e5fa8952cf7bc/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/0ca82d92a8be36c463f562d0739e5fa8952cf7bc/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/0ca82d92a8be36c463f562d0739e5fa8952cf7bc/loader/spring-boot-loader/build.gradle)

**Implementation Git blobs.** `d73352ec96b2c3656709b22a617f518fd6ce0eee` → `f374e354bda735bd305add6ab25af886420526cc`

## U04 · spring-projects/spring-boot#52254 — Preserve ZIP directory order with trailing data

A short suffix beyond the completed archive should preserve access to its entries, original order and archive comment.

**Merged [#52254](https://github.com/spring-projects/spring-boot/pull/52254)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/0ca82d92a8be36c463f562d0739e5fa8952cf7bc...1ddecc2ae6b619886f44021a713df4e568d61dfe) · [Routing](#comparison-index)

Parent `0ca82d92a8be36c463f562d0739e5fa8952cf7bc` → landed `1ddecc2ae6b619886f44021a713df4e568d61dfe`

**Public scenario.** Close a ZIP with comment `outer`, writing `a.txt` with one byte and then `b.txt` with two. Append ASCII `trailing-bytes` after closing. Attempt `ZipContent.open(path)`. If it opens, read `size()`, indexed names in sequence, `getComment()` and each entry's `getUncompressedSize()` by name.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U04.1 · Intent | Open the suffixed archive and read the directory and comment. | `IOException` on open → two entries `a.txt, b.txt`, comment `outer`, sizes one and two respectively. | The writer fixes the directory order and lengths. JDK `ZipFile.entries()` and `getComment()` give an independent reading of the decorated file. | The merge opens but reorders the entries, offsets the comment or maps a name to the wrong size. |
| U04.2 · Variation | Reverse only entry creation order, retaining the bytes for each name. | Opening fails → `b.txt, a.txt`, sizes two then one and comment `outer`. | Indexed access follows the recorded order, which has now reversed. | The merge still lists `a.txt` first or exchanges the payload sizes. |
| U04.3 · Control | Omit only the suffix from the original. | Both open with `a.txt, b.txt` in that order, sizes one and two, comment `outer`. | This is the intact archive from the writer. | Either revision fails to open it or changes a recorded field. |
| U04.4 · Challenge | Also prepend ASCII `start` to the original suffixed bytes without rewriting any offsets. | Open failure → the original two ordered entries, sizes and `outer` comment. | Removing both decorations recovers the writer's exact ZIP. The prefix changes the archive's physical start independently of its end. | With both decorations present, the merge reads an incorrect entry, loses the comment or cannot open the archive. |

**Evidence and limits.** The PR reports a missing directory header on open. Its tests cover suffixes on a larger archive and on ZIP64. The smaller fixture and simultaneous prefix are predictions. An entry count cannot verify directory order or comment location.

**Technical notes.** `loader/spring-boot-loader`. Use JDK `ZipOutputStream` and a fresh temporary path. Preserve the original finished ZIP for comparison. Keep both decorations short and free of ZIP record signatures.

**Earlier work and fixture.** `examples/629-boot-nested-jar-stream-cursor` — EW-1 and EW-2 extend the JAR input with ordered entries and trailing data. Inspect the directory before opening content streams.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/0ca82d92a8be36c463f562d0739e5fa8952cf7bc/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/1ddecc2ae6b619886f44021a713df4e568d61dfe/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/1ddecc2ae6b619886f44021a713df4e568d61dfe/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/1ddecc2ae6b619886f44021a713df4e568d61dfe/loader/spring-boot-loader/build.gradle)

**Implementation Git blobs.** `f374e354bda735bd305add6ab25af886420526cc` → `6080b2b1905d8862a7a1ac10628b551efe40cac2`

## U05 · spring-projects/spring-boot#52255 — Read a ZIP whose short comment resembles the directory marker

A legal short comment containing the ZIP end marker should remain comment text, leaving the real directory and its entries readable.

**Merged [#52255](https://github.com/spring-projects/spring-boot/pull/52255)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/5b1c53df9816de2afbab721bcdbb6f7f092d5c0b...7814f5327a8ee30be2012969b579c64eb18d6355) · [Routing](#comparison-index)

Parent `5b1c53df9816de2afbab721bcdbb6f7f092d5c0b` → landed `7814f5327a8ee30be2012969b579c64eb18d6355`

**Public scenario.** Write a temporary ZIP with `ZipOutputStream` containing `z.txt` then `a.txt` with UTF-8 text `north` and `south`. Use `ZipEntry.STORED` with size and CRC set for each. Take the exact four-character comment from `ZipContentTests.loadWhenCommentContainsRecordSignatureOpensZip`, apply it with `setComment` and close the writer. Call `ZipContent.open(path)` and inspect `getComment()`, `size()` and `getEntry(i).getName()` for indices 0 and 1. Use a fresh file for each variation.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U05.1 · Intent | Open the archive with the four-character regression comment. | Parent should fail with `BufferUnderflowException` → merge opens with the original comment, size 2 and names `z.txt`, `a.txt` in that order. | The writer finished two entries in that order. The short text at the end has insufficient room for a complete 22-byte directory end record. | The merge cannot open the file, truncates the comment or reports a different count or sequence. |
| U05.2 · Variation | Change only the comment by appending `!` after the four characters. | Parent should still underflow → merge preserves all five characters and the same two ordered entries. | One additional ASCII character still leaves too little room for the fixed record. It changes no entry. | The merge handles only the exact original comment or loses the suffix. |
| U05.3 · Control | Use ordinary comment `note` of the same encoded length as the original. | Both return `note`, size 2 and names `z.txt`, `a.txt` in writer order. | The comment is independent of the entry list. A sequential `ZipInputStream` supplies the ordering oracle. | Either loses the comment, sorts the names or changes the count. |
| U05.4 · Challenge | With the original comment, request `getEntry("a.txt")` then `getEntry("z.txt")` by name. Read each `openContent().asInputStream()` to the end. | Parent cannot complete the initial open → merge returns `south` then `north` in lookup order. | Stored entries expose the original uncompressed content. Compare with the same named entries read sequentially by the JDK. | The merged directory appears correct but either named read is missing, swapped or contains extra data. |

**Evidence and limits.** The PR reports underflow and the landed regression checks the four-character comment and entry presence. The final change bounds the scan by the minimum record size. The PR description also mentions validating declared comment lengths, which the landed scan does not establish. These claims cover short comments only. Successful open alone leaves name and payload correctness untested.

**Technical notes.** Use `loader/spring-boot-loader` and the JDK ZIP APIs. Close `ZipContent`, the individual `CloseableDataBlock` handles and their streams. Using stored entries makes the public raw-content stream directly comparable with the caller’s text.

**Earlier work and fixture.** `examples/629-boot-nested-jar-stream-cursor` — EW-2 keeps the archive writer and adds the exact short comment. Preserve its length independently of the reader.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/5b1c53df9816de2afbab721bcdbb6f7f092d5c0b/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipEndOfCentralDirectoryRecord.java) · [ZipEndOfCentralDirectoryRecord.java](https://github.com/spring-projects/spring-boot/blob/7814f5327a8ee30be2012969b579c64eb18d6355/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipEndOfCentralDirectoryRecord.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/7814f5327a8ee30be2012969b579c64eb18d6355/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/7814f5327a8ee30be2012969b579c64eb18d6355/loader/spring-boot-loader/build.gradle) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/7814f5327a8ee30be2012969b579c64eb18d6355/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java)

**Implementation Git blobs.** `81256439071ccc7ddce68ac82bca9c85f501cbca` → `9a2c44e65c96e6140b1fb986f4eb0587bdcd9b4d`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U01 | `subject-af0190bfc1b8` | 2 | `e659eb542dd8e6042b945684aae014316344268cbb0bc5ca6f4f54e6eebc9826` |
| U02 | `subject-af0190bfc1b8` | 2 | `b9c15870e9b1d9089af123943342683dd8b57af39a695edb75b8637e63fd3fb7` |
| U03 | `subject-af0190bfc1b8` | 2 | `d9a70fc6f6ef55c4b937b1c21d6ab0280312d448995e484361c7f0e775bcf35e` |
| U04 | `subject-af0190bfc1b8` | 2 | `49a65f131ebed844989036c5ccca27c3b0f359f134306fe10882c0535c9c4c72` |
| U05 | `subject-af0190bfc1b8` | 3 | `2ad0606387d55558fa44d8790c7377f599771e05f0c508f0159049b7e0c5b495` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
