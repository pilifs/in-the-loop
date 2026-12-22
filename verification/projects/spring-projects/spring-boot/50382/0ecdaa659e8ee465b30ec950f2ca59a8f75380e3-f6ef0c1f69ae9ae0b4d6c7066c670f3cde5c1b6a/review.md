# Proof Workflow review

Spring Boot #50382 · Reject file sizes that cannot fit a buildpack content length

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U42.1 to U42.4 are the brief’s. Rows U42.5 to U42.6 were added by this run and registered with them, before any measurement. The observations are of `Content.of(File)` in the two pinned spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform archives (3.5.15-SNAPSHOT) with Spring Framework 6.2.18 and Commons Compress 1.27.1 on Temurin 17.0.21+9. The pins are on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J3), and the caller is compiled and run on that JDK too. The class path is the module’s runtime scope as setup recorded it. In rows U42.1 to U42.4 the file is a subclass of `java.io.File` that overrides `length()` alone, as the brief asks: no file exists and nothing is opened. Rows U42.5 and U42.6 use a plain `java.io.File` on a real file. The one of 4294967303 bytes is sparse: its length is set with `RandomAccessFile.setLength`, so no data block is allocated, and the answer says so if the file system refuses. The 8192 bytes that the parent’s tar failure names are the buffer of `InputStream.transferTo` on JDK 17. The change to `LogUpdateEvent` in the same pull request is outside the rows, as the brief says. No Docker daemon is contacted.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `0ecdaa659e8e`.** The original JVM observation was `{"return": "length() gives the long 2147483648, which narrows to the int -2147483648; Content.of(file) throws java.lang.IllegalArgumentException('size' must not be negative), no cause"}`.

**Landed revision `f6ef0c1f69ae`.** The original JVM observation was `{"return": "length() gives the long 2147483648, which narrows to the int -2147483648; Content.of(file) throws java.lang.IllegalStateException('file' is too large (2147483648 bytes) to be used as content), no cause"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3...f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50382) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U42.1

`IllegalArgumentException` complaining that size is negative → `IllegalStateException` identifying an oversized file of `2147483648` bytes.

Report `2147483648L` bytes.

One above the signed `int` maximum narrows to the most negative integer. The actual length is positive.

Falsifier — The merge attributes the error to a negative size, drops the full count or returns content.

Alternative implementation — The merge attributes the error to a negative size, drops the full count or returns content.

Distinguishing public observation — Report `2147483648L` bytes. `IllegalArgumentException` complaining that size is negative → `IllegalStateException` identifying an oversized file of `2147483648` bytes.

Independent control — U42.3 — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "length() gives the long 2147483648, which narrows to the int -2147483648; Content.of(file) throws java.lang.IllegalArgumentException('size' must not be negative), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "length() gives the long 2147483648, which narrows to the int -2147483648; Content.of(file) throws java.lang.IllegalStateException('file' is too large (2147483648 bytes) to be used as content), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

### Variation · U42.2

Content reporting zero bytes → `IllegalStateException` naming `4294967296` bytes.

Change only the reported length to `4294967296L`.

This value has 32 zero low bits, so a guard limited to negative narrowed values misses it.

Falsifier — A seemingly empty item is still accepted on the merge.

Alternative implementation — A seemingly empty item is still accepted on the merge.

Distinguishing public observation — Change only the reported length to `4294967296L`. Content reporting zero bytes → `IllegalStateException` naming `4294967296` bytes.

Independent control — U42.3 — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "length() gives the long 4294967296, which narrows to the int 0; Content.of(file) returns content, size() 0"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "length() gives the long 4294967296, which narrows to the int 0; Content.of(file) throws java.lang.IllegalStateException('file' is too large (4294967296 bytes) to be used as content), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

### Control · U42.3

Both return content with `size() == 2147483647`.

Report `2147483647L`.

The largest signed positive `int` remains representable.

Falsifier — Either revision rejects the inclusive upper boundary or changes it.

Alternative implementation — Either revision rejects the inclusive upper boundary or changes it.

Distinguishing public observation — Report `2147483647L`. Both return content with `size() == 2147483647`.

Independent control — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "length() gives the long 2147483647, which narrows to the int 2147483647; Content.of(file) returns content, size() 2147483647"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "length() gives the long 2147483647, which narrows to the int 2147483647; Content.of(file) returns content, size() 2147483647"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

### Challenge · U42.4

The consumer records `[7, 7]` → only `[7]`, with the second construction rejected as too large.

Compare two declared lengths, `7L` and `4294967303L`, by passing each successful result to a consumer that records `size()`.

The lengths differ by exactly `2^32` and have identical low bits. A seven-byte inventory entry must represent only the small input.

Falsifier — The merge admits the second item under the same length, or the valid first item fails.

Alternative implementation — The merge could refuse only a length whose narrowed value is negative or zero. A length that narrows to a small positive number would then still be accepted as a seven-byte item.

Distinguishing public observation — Ask for content of two files that report 7 and 4294967303 bytes, hand each content that comes back to a consumer that records `size()` and nothing else, and read what the consumer holds afterwards.

Independent control — U42.3 — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "first: length() gives the long 7, which narrows to the int 7; Content.of(file) returns content, size() 7; second: length() gives the long 4294967303, which narrows to the int 7; Content.of(file) returns content, size() 7; the consumer recorded [7, 7]"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "first: length() gives the long 7, which narrows to the int 7; Content.of(file) returns content, size() 7; second: length() gives the long 4294967303, which narrows to the int 7; Content.of(file) throws java.lang.IllegalStateException('file' is too large (4294967303 bytes) to be used as content), no cause; the consumer recorded [7]"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

### Challenge · U42.5

Content with `size() == 7`, and the tar writer throws `IOException` when the first 8192 bytes arrive for an entry declared as 7 → `IllegalStateException` naming `4294967303` bytes, and no layout is written.

Make a real file of 4294967303 bytes, sparse, and pass a plain `java.io.File` for it to `Content.of`. Hand the content to the module’s own tar layout with `TarArchive.of(...).writeTo`.

A real file reports its length through the same `File.length()`. The tar entry is declared with `size()` before the stream is copied, and Commons Compress refuses data beyond the declared size.

Falsifier — The merge returns content for the real file, or the parent’s archive is written without a failure.

Alternative implementation — The overridden `length()` of rows U42.1 to U42.4 could be an artefact that no real file reproduces, and the wrong size could be harmless where it is used. A real file handed to the writer that Boot itself uses shows where the parent fails and with what message.

Distinguishing public observation — Make a real file of 4294967303 bytes, sparse, and pass a plain `java.io.File` for it to `Content.of`. Hand the content to the module’s own tar layout with `TarArchive.of(...).writeTo`. Content with `size() == 7`, and the tar writer throws `IOException` when the first 8192 bytes arrive for an entry declared as 7 → `IllegalStateException` naming `4294967303` bytes, and no layout is written.

Independent control — U42.3 — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "Files.size gives 4294967303 for a plain java.io.File, which narrows to the int 7; Content.of(file) returns content, size() 7; TarArchive.writeTo throws java.io.IOException(Request to write '8192' bytes exceeds size in header of '7' bytes for entry 'payload'), no cause"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "Files.size gives 4294967303 for a plain java.io.File, which narrows to the int 7; Content.of(file) throws java.lang.IllegalStateException('file' is too large (4294967303 bytes) to be used as content), no cause; no layout is written"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

### Variation · U42.6

Both return content with `size() == 7`, and the archive read back holds one entry `payload` of 7 bytes with those bytes.

Change only the real file’s length to 7 bytes, `41` to `47`, and write it through the same tar layout.

A file within the range is the ordinary case, and it shows that the consumer of U42.5 works when the declared size is true.

Falsifier — Either revision refuses the file, or the entry differs from the file.

Alternative implementation — The failure in U42.5 could come from the consumer as this caller set it up, whatever the size. The same consumer on a small real file tells that apart.

Distinguishing public observation — Change only the real file’s length to 7 bytes, `41` to `47`, and write it through the same tar layout. Both return content with `size() == 7`, and the archive read back holds one entry `payload` of 7 bytes with those bytes.

Independent control — U42.3 — The largest signed positive `int` remains representable.

Independent control — U42.3

- **parent** · finite original JVM · matched. {"return": "Files.size gives 7 for a plain java.io.File, which narrows to the int 7; Content.of(file) returns content, size() 7; TarArchive.writeTo returns; the archive read back holds entry payload header size 7 data (7)=41 42 43 44 45 46 47"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)
- **fix** · finite original JVM · matched. {"return": "Files.size gives 7 for a plain java.io.File, which narrows to the int 7; Content.of(file) returns content, size() 7; TarArchive.writeTo returns; the archive read back holds entry payload header size 7 data (7)=41 42 43 44 45 46 47"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json)

## Preservation and coverage

Registered controls include U42.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.0 minutes after submission.

[`20261222-101238-boot-u41-u45-resourc-u42-b05e78c7` job specification](../../../../../jobs/2026/12/22/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/fresh-builds.json)

- fix spring-boot-buildpack-platform-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-buildpack-platform-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/execution.json)

examples/628-boot-inspected-content-slice/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, makes content with `InspectedContent`, reads back `size()` and writes the content through `TarArchive.of` into an archive that it reads again with Commons Compress. What is kept is the reading of `size()` and, in rows U42.5 and U42.6, that tar layout as the consumer. The content comes from `Content.of(File)` here. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and bytes as hex. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
