# Spring Boot U41–U45 · Archive, buildpack and configuration inputs

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Check how Boot handles an absent JAR comment, an oversized input, a borderline image name, a nameless projection method and a file whose encoding differs from the JVM default. Observe the content or failure where it first reaches a consumer.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U41** | [#52508](https://github.com/spring-projects/spring-boot/pull/52508) | Read an absent archive comment through ZIP and JAR views |
| **U42** | [#50382](https://github.com/spring-projects/spring-boot/pull/50382) | Reject file sizes that cannot fit a buildpack content length |
| **U43** | [#52828](https://github.com/spring-projects/spring-boot/pull/52828) | Parse Docker repository separators consistently |
| **U44** | [#53002](https://github.com/spring-projects/spring-boot/pull/53002) | Report missing JSON property names at proxy invocation |
| **U45** | [#53040](https://github.com/spring-projects/spring-boot/pull/53040) | Read UTF-8 config tree text on a Latin-1 JVM |

## Setup and shared fixtures

Use fresh files and streams. Record a supplied length independently from any length returned by the product. Keep the buildpack platform module separate from the archive loader and core module. Exercise image references and projections in memory without contacting a registry.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1.** Adapt the temporary directory and direct `getProperty` reader from `examples/594-boot-config-tree-root-spelling` for U45. Hold the directory spelling fixed and vary the text. Record the actual default charset before trusting a difference.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U41 · spring-projects/spring-boot#52508 — Read an absent archive comment through ZIP and JAR views

An open archive with no comment should return `null`, including when accessed as a nested JAR.

**Merged [#52508](https://github.com/spring-projects/spring-boot/pull/52508)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/fc1dc39b342644ada72cc43f39ad7abde976ac67...099ddaebbc753f9a6a713019965e1b88220b4b5d) · [Routing](#comparison-index)

Parent `fc1dc39b342644ada72cc43f39ad7abde976ac67` → landed `099ddaebbc753f9a6a713019965e1b88220b4b5d`

**Public scenario.** Use `JarOutputStream` without a manifest or archive comment to write `1.dat` with one data byte. Call `ZipContent.open(path)` and read `getComment()` on the open handle. Capture any cause, then verify `getEntry("1.dat")` still resolves. Compare the same file with JDK `JarFile`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U41.1 · Intent | Read the archive comment with no comment present. | `UncheckedIOException` wrapping `EOFException` → `null`, with the entry available on both. | The documented absent value is `null` and JDK `JarFile.getComment()` distinguishes it from empty text. | The merge throws or returns an empty string. |
| U41.2 · Variation | Add only an entry comment `entry-note` to `1.dat`. | The archive read still gives the EOF failure → `null`. JDK entry lookup returns `entry-note` on both. | Entry and archive comments have different owners. | The merged archive returns the entry note or reports a failed read. |
| U41.3 · Control | Starting from the original, set the archive comment to `outer`. | Both return `outer` and resolve `1.dat`. | The writer explicitly supplied a nonempty archive comment. | Either revision returns null or discards part of the text. |
| U41.4 · Challenge | On the original file call `new NestedJarFile(file).getComment()` while open alongside the JDK reader. | Boot throws the wrapped EOF failure → Boot returns `null`. JDK returns `null` in both runs. | A consumer using the JAR interface expects the same absence semantics as `JarFile`. | Only the direct ZIP view returns null on the merge. |

**Evidence and limits.** The PR describes both exceptions. The landed ZIP and JAR tests cover the absent comment on open receivers. The entry-only variation tests a separate metadata field. Merely checking that the archive can be opened misses the failure.

**Technical notes.** `loader/spring-boot-loader`. Use `org.springframework.boot.loader.jar.NestedJarFile` and `org.springframework.boot.loader.zip.ZipContent` over the same temporary JAR. Close the readers independently after all observations.

**Earlier work and fixture.** `examples/629-boot-nested-jar-stream-cursor` — Reuse a one-entry archive with independently opened readers. Distinguish an entry comment from the archive comment.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContent.java](https://github.com/spring-projects/spring-boot/blob/099ddaebbc753f9a6a713019965e1b88220b4b5d/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/zip/ZipContent.java) · [ZipContentTests.java](https://github.com/spring-projects/spring-boot/blob/099ddaebbc753f9a6a713019965e1b88220b4b5d/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/zip/ZipContentTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/099ddaebbc753f9a6a713019965e1b88220b4b5d/loader/spring-boot-loader/build.gradle)

**Implementation Git blobs.** `c6b65e6e0454826a88f33b4b8c527f882133b48e` → `a0af8071d11055dc7f070b63458798c4cda63967`

## U42 · spring-projects/spring-boot#50382 — Reject file sizes that cannot fit a buildpack content length

Callers creating buildpack `Content` from a file should get a size-specific failure before any oversized length can wrap into a plausible `int`.

**Merged [#50382](https://github.com/spring-projects/spring-boot/pull/50382)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3...f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a) · [Routing](#comparison-index)

Parent `0ecdaa659e8ee465b30ec950f2ca59a8f75380e3` → landed `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a`

**Public scenario.** Supply `Content.of(file)` with a `File` subclass overriding `length()` to return a chosen `long`. Record the exception class and message at construction or read the resulting `size()`. The probe only asks for a declared size, so no bytes need to be opened or allocated.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U42.1 · Intent | Report `2147483648L` bytes. | `IllegalArgumentException` complaining that size is negative → `IllegalStateException` identifying an oversized file of `2147483648` bytes. | One above the signed `int` maximum narrows to the most negative integer. The actual length is positive. | The merge attributes the error to a negative size, drops the full count or returns content. |
| U42.2 · Variation | Change only the reported length to `4294967296L`. | Content reporting zero bytes → `IllegalStateException` naming `4294967296` bytes. | This value has 32 zero low bits, so a guard limited to negative narrowed values misses it. | A seemingly empty item is still accepted on the merge. |
| U42.3 · Control | Report `2147483647L`. | Both return content with `size() == 2147483647`. | The largest signed positive `int` remains representable. | Either revision rejects the inclusive upper boundary or changes it. |
| U42.4 · Challenge | Compare two declared lengths, `7L` and `4294967303L`, by passing each successful result to a consumer that records `size()`. | The consumer records `[7, 7]` → only `[7]`, with the second construction rejected as too large. | The lengths differ by exactly `2^32` and have identical low bits. A seven-byte inventory entry must represent only the small input. | The merge admits the second item under the same length, or the valid first item fails. |

**Evidence and limits.** The added file test covers only the first oversized value. Any-exception checks would miss the old misleading failure and the accepted wraparound. The separate Docker log event change in this PR is outside the file-size claim.

**Technical notes.** Use `spring-boot-buildpack-platform` under the 3.5.x tools project and Spring Core. Retain `long` inputs throughout the fixture. The factory defers opening a stream until `writeTo`, so this metadata check needs no file contents or Docker daemon.

**Earlier work and fixture.** `examples/628-boot-inspected-content-slice` — Adapt the size observation for the buildpack Content type. Use declared file lengths so the test needs no large allocation.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3/spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/io/Content.java) · [Content.java](https://github.com/spring-projects/spring-boot/blob/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/io/Content.java) · [ContentTests.java](https://github.com/spring-projects/spring-boot/blob/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/src/test/java/org/springframework/boot/buildpack/platform/io/ContentTests.java) · [spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/build.gradle](https://github.com/spring-projects/spring-boot/blob/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/build.gradle) · [LogUpdateEvent.java](https://github.com/spring-projects/spring-boot/blob/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/docker/LogUpdateEvent.java)

**Implementation Git blobs.** `ca732c47cf9cdc9c15b31a4be5b4e76fb6e70ede` → `7bf67a27be7ae5c600612fe031581185d3b41346`

## U43 · spring-projects/spring-boot#52828 — Parse Docker repository separators consistently

Both buildpack and Docker Compose callers should be able to use repository names with long runs of hyphens and reject adjacent dots or mixed separators.

**Merged [#52828](https://github.com/spring-projects/spring-boot/pull/52828)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/095685d86c7e268ba3d2175df1001b8f406b25e4...68f823ceabc77d1786ec0ff416bb128dc13ce93b) · [Routing](#comparison-index)

Parent `095685d86c7e268ba3d2175df1001b8f406b25e4` → landed `68f823ceabc77d1786ec0ff416bb128dc13ce93b`

**Public scenario.** Pass each string independently to public `ImageReference.of(String)` in `org.springframework.boot.buildpack.platform.docker.type` and `org.springframework.boot.docker.compose.core`. Record `IllegalArgumentException` or the exact `toString()` value. On success, also check `getDomain()`, `getName()`, `getTag()` and `getDigest()`. For `team/X:1.0` the canonical result is `docker.io/team/X:1.0` with fields `(docker.io, team/X, 1.0, null)`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U43.1 · Intent | Parse `team/my---app:1.0` with both parsers. | Both go from `IllegalArgumentException` to the canonical form for `my---app`. | The distribution grammar allows a nonempty run of hyphens between alphanumeric segments. | Either parser rejects three hyphens on the merge or changes the repository name. |
| U43.2 · Variation | Change only the separator from `---` to `..`, giving `team/my..app:1.0`. | Both go from the canonical form for `my..app` to `IllegalArgumentException`. | A dot must separate nonempty segments. Two consecutive dots leave one empty. | Either merged parser accepts or silently normalizes the doubled dot. |
| U43.3 · Control | Parse `team/my__app:1.0`. | Both revisions of both parsers return the canonical form for `my__app`. | A double underscore is specifically allowed as one separator. | Rejection or collapse to a single underscore by either parser. |
| U43.4 · Challenge | Parse `registry.example:5000/team/my---app:1.0`. Feed each successful rendering to the other parser and read all fields again. | Before, both initial parses throw `IllegalArgumentException`. After, both directions preserve the full input and `(registry.example:5000, team/my---app, 1.0, null)`. | The port belongs to the registry and the last colon introduces the tag. Neither changes the repository grammar. | The port is lost, parsed as a tag, or the two parsers cannot consume each other’s output. |

**Evidence and limits.** The PR and both parameterized test suites cover valid and invalid separators. The [distribution grammar](https://github.com/distribution/reference/blob/ff14fafe2236e51c2894ac07d4bdfc778e96d682/regexp.go#L41-L48) independently distinguishes the three forms. The registry round trip is a prediction. Agreement alone would miss the same bug in both implementations.

**Technical notes.** Use [buildpack ImageReference](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/docker/type/ImageReference.java) and [Compose ImageReference](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/core/ImageReference.java) with the [Compose build](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/core/spring-boot-docker-compose/build.gradle) and [Compose tests](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/core/spring-boot-docker-compose/src/test/java/org/springframework/boot/docker/compose/core/ImageReferenceTests.java). Keep the two types fully qualified. Parsing is local and requires neither a Docker daemon nor registry access. Build both the platform and Compose modules at each revision. A single parser run gives only partial coverage.

**Earlier work and fixture.** `examples/647-boot-buildpack-cache-selection` — Use the buildpack module wiring as a starting point. Add the Compose parser as an independent consumer of rendered names.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/095685d86c7e268ba3d2175df1001b8f406b25e4/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/docker/type/Regex.java) · [Regex.java](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/docker/type/Regex.java) · [ImageReferenceTests.java](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/buildpack/spring-boot-buildpack-platform/src/test/java/org/springframework/boot/buildpack/platform/docker/type/ImageReferenceTests.java) · [buildpack/spring-boot-buildpack-platform/build.gradle](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/buildpack/spring-boot-buildpack-platform/build.gradle) · [Compose Regex.java](https://github.com/spring-projects/spring-boot/blob/68f823ceabc77d1786ec0ff416bb128dc13ce93b/core/spring-boot-docker-compose/src/main/java/org/springframework/boot/docker/compose/core/Regex.java)

**Implementation Git blobs.** `2a1fa190da540edf401c5908b2965b6dcf35eda6` → `b04e81c81ffab37bde72dbe4e0b631a4e6c9c84e`

## U44 · spring-projects/spring-boot#53002 — Report missing JSON property names at proxy invocation

A buildpack JSON projection method named only `get` or `is` should report a missing property name through `IllegalStateException`.

**Merged [#53002](https://github.com/spring-projects/spring-boot/pull/53002)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd...e27cc0d10a1d2ae929429e8c0b690a74c4229078) · [Routing](#comparison-index)

Parent `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd` → landed `e27cc0d10a1d2ae929429e8c0b690a74c4229078`

**Public scenario.** Define a public `MappedObject` subclass with a `JsonNode` constructor calling `super(node, MethodHandles.lookup())`. Expose `of(json, Subclass::new)` and `valueAt("/person", Person.class)` via public wrappers. Supply `{"person":{"name":"Ada"}}` and a public interface with zero-argument abstract `String` methods `get()`, `is()` and `getName()`. Require projection creation to succeed, then record the exact exception at each failing call and the next valid read.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U44.1 · Intent | Invoke `get()` on a fresh projection. | Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with message `Missing name`. | Removing the accessor prefix leaves no property. The upstream contract check identifies that invalid state and its diagnostic. | The merge returns null, throws an indexing exception or fails at projection creation. |
| U44.2 · Variation | Change only the invoked method to `is()`. | Parent throws `StringIndexOutOfBoundsException` → merge throws `IllegalStateException` with `Missing name`. | The second supported prefix also consumes the entire method name. The projection and return type are unchanged. | The second prefix leaks the indexing failure or produces a different diagnostic on the merge. |
| U44.3 · Control | Call `getName()` first on an unused projection. | Both return the string `Ada`. | The input explicitly supplies the key `name` at the chosen JSON pointer. | A valid accessor fails, returns null or reads a different property. |
| U44.4 · Challenge | Catch the exception from `get()` and call `getName()` twice on that same proxy. | Both reads return `Ada` on each revision, after the revision-specific exception. | A malformed accessor cannot change the selected JSON object. Compare with the same field read from an independent parse. | A later read fails or differs from the original name. |

**Evidence and limits.** `MappedObjectTests` checks `get()` at invocation time. The PR reports the indexing exception on its unpatched development branch. The exact parent, the `is()` case and recovery on a reused projection remain predictions. Merely catching a runtime exception misses the distinction.

**Technical notes.** Use `buildpack/spring-boot-buildpack-platform` with its `tools.jackson.databind.JsonNode` and Spring Core. Keep the constructor and wrappers in the caller subclass to exercise the protected extension API, with no reflective access to the invocation handler.

**Earlier work and fixture.** `examples/647-boot-buildpack-cache-selection` — Reuse the platform module classpath. Add an independent projection interface and follow the failed call with a valid one.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/json/MappedObject.java) · [MappedObject.java](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/buildpack/spring-boot-buildpack-platform/src/main/java/org/springframework/boot/buildpack/platform/json/MappedObject.java) · [MappedObjectTests.java](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/buildpack/spring-boot-buildpack-platform/src/test/java/org/springframework/boot/buildpack/platform/json/MappedObjectTests.java) · [buildpack/spring-boot-buildpack-platform/build.gradle](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/buildpack/spring-boot-buildpack-platform/build.gradle)

**Implementation Git blobs.** `5363165797a4d8a55ed193e0a19625b7db6a2b0d` → `05eec24637a8984243a28df223eab4bf170a70c9`

## U45 · spring-projects/spring-boot#53040 — Read UTF-8 config tree text on a Latin-1 JVM

Text from a config tree should decode as UTF-8 even when the JVM default charset differs. The value also exposes the original file as a stream.

**Merged [#53040](https://github.com/spring-projects/spring-boot/pull/53040)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e910a218832e0ab547ac4d02c28b9a12524d4b83...925a616daafee1648e0b5d0da14a2b6fced85938) · [Routing](#comparison-index)

Parent `e910a218832e0ab547ac4d02c28b9a12524d4b83` → landed `925a616daafee1648e0b5d0da14a2b6fced85938`

**Public scenario.** Use a JDK 17 runner with `Charset.defaultCharset()` verified as ISO-8859-1. Write `café` without a newline to `label` in an empty directory using `Files.writeString` and explicit UTF-8. Construct `new ConfigTreePropertySource("tree", directory)`, call `getProperty("label")` and read the returned `Value` as text. Use fresh directories for changed content.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U45.1 · Intent | Read `toString()` on the value for `café`. | Parent yields `cafÃ©` → merge yields `café`. | The two UTF-8 bytes for `é` decode separately as U+00C3 and U+00A9 under Latin-1. The source string fixes the intended text. | The merge returns five characters, substitutes a character or drops the accent. |
| U45.2 · Variation | Change only the file text to `€`. | Parent yields three characters matching the Latin-1 decoding of the file → merge yields just U+20AC. | The UTF-8 encoding of the euro sign spans three bytes. Compare to the independently supplied one-character string. | The merged string has any other length or code point. |
| U45.3 · Control | Store only ASCII `cafe`. | Both return exactly `cafe`. | All four characters share the same encoding in both charsets. | Either revision changes the spelling or adds whitespace. |
| U45.4 · Challenge | For `café`, follow the text read with `length()`, `charAt(3)` and a full read of `getInputStream()` on the same value. | Parent reports 5 and U+00C3 → merge reports 4 and U+00E9. On both, the stream equals the original file byte for byte. | A `CharSequence` must agree with its text. A separate UTF-8 reader over the original file distinguishes correct decoding from altered storage. | Text looks correct but the character access disagrees, or reading the value changes the stream content. |

**Evidence and limits.** The PR reports that the added non-ASCII regression failed before the change when the test task used ISO-8859-1. A UTF-8 default can mask the problem. The specific character and stream checks here are predictions.

**Technical notes.** Use `core/spring-boot` with Spring Core and the public `org.springframework.boot.env` API. Set the verification JVM default at startup, for example with `-Dfile.encoding=ISO-8859-1` on JDK 17. Check the actual default before reading the fixture and compare Java strings directly to avoid console encoding effects. Leave automatic trimming off.

**Earlier work and fixture.** `examples/594-boot-config-tree-root-spelling` — EW-1 keeps the direct property read and adds separate stream and character comparisons. Record both before closing the directory.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e910a218832e0ab547ac4d02c28b9a12524d4b83/core/spring-boot/src/main/java/org/springframework/boot/env/ConfigTreePropertySource.java) · [ConfigTreePropertySource.java](https://github.com/spring-projects/spring-boot/blob/925a616daafee1648e0b5d0da14a2b6fced85938/core/spring-boot/src/main/java/org/springframework/boot/env/ConfigTreePropertySource.java) · [ConfigTreePropertySourceTests.java](https://github.com/spring-projects/spring-boot/blob/925a616daafee1648e0b5d0da14a2b6fced85938/core/spring-boot/src/test/java/org/springframework/boot/env/ConfigTreePropertySourceTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/925a616daafee1648e0b5d0da14a2b6fced85938/core/spring-boot/build.gradle)

**Implementation Git blobs.** `b7e0288a46361e81398c666c3efd41d5d420e905` → `df77ce01b86be437a47efe2e91e07092146a5773`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U41 | `subject-af0190bfc1b8` | 3 | `cf708ee20c51a6c6ed59a57de156cfabce5aca3d834d84e7d36546be29c7e88f` |
| U42 | `subject-af0190bfc1b8` | 4 | `8fd4a441c53ee3a9658ba1ceb84bd487a038ba0019c9d08824b318c7645e7721` |
| U43 | `subject-af0190bfc1b8` | 4 | `18746505d6a66f9fab2e3fd7d85494240837982efb1fb8ae6e626e9ad0aea370` |
| U44 | `subject-af0190bfc1b8` | 2 | `c49fce3c6a4823d1f28d7f0ca864c14f10aeca5e4f07c0bc9aaecbb621ba83bf` |
| U45 | `subject-af0190bfc1b8` | 2 | `d357a1a312481e8d6afee9dc76eb9687557a9140d653c1b1434d3e96a19eb470` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
