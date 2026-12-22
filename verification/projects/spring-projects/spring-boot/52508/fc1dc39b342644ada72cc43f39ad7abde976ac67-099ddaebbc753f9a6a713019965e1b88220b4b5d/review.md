# Proof Workflow review

Spring Boot #52508 · Read an absent archive comment through ZIP and JAR views

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U41.1 to U41.4 are the brief’s. Rows U41.5 to U41.6 were added by this run and registered with them, before any measurement. The observations are of `ZipContent` and `NestedJarFile` in the two pinned loader/spring-boot-loader archives (4.0.10-SNAPSHOT) on Temurin 25.0.5+8. The loader’s jar is the whole class path besides the caller (setup’s J7). U41.4 differs from the brief’s wording in one point: `new NestedJarFile(file)` is package-private at both pins, so no caller outside Boot’s package can make that call. The row uses the public constructor `NestedJarFile(File, String)` on a container that stores the original file byte for byte. The landed test `jarGetCommentWhenHasNoCommentAlignsWithJdkJar`, which is in Boot’s package and uses the one-argument constructor, ran at setup and failed on the parent’s code. Every archive is written inside the observation JVM with one fixed entry time. An archive written with an empty comment has the bytes of one written with none (checked with the JDK alone), so the two are one input and have no history of their own. The length that the end record declares is read from the bytes by the caller, with no reader of either library. A `jar:nested:` URL, a launched application, a ZIP64 archive, an archive with bytes in front of it and a signed archive are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `fc1dc39b3426`.** The original JVM observation was `{"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"}`.

**Landed revision `099ddaebbc75`.** The original JVM observation was `{"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment null, then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/fc1dc39b342644ada72cc43f39ad7abde976ac67...099ddaebbc753f9a6a713019965e1b88220b4b5d) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52508) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U41.1

`UncheckedIOException` wrapping `EOFException` → `null`, with the entry available on both.

Read the archive comment with no comment present.

The documented absent value is `null` and JDK `JarFile.getComment()` distinguishes it from empty text.

Falsifier — The merge throws or returns an empty string.

Alternative implementation — The merge throws or returns an empty string.

Distinguishing public observation — Read the archive comment with no comment present. `UncheckedIOException` wrapping `EOFException` → `null`, with the entry available on both.

Independent control — U41.3 — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment null, then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

### Variation · U41.2

The archive read still gives the EOF failure → `null`. JDK entry lookup returns `entry-note` on both.

Add only an entry comment `entry-note` to `1.dat`.

Entry and archive comments have different owners.

Falsifier — The merged archive returns the entry note or reports a failed read.

Alternative implementation — The merged archive returns the entry note or reports a failed read.

Distinguishing public observation — Add only an entry comment `entry-note` to `1.dat`. The archive read still gives the EOF failure → `null`. JDK entry lookup returns `entry-note` on both.

Independent control — U41.3 — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, size 1, comment String(10)=entry-note; JDK JarFile: comment null, 1.dat comment String(10)=entry-note data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent: kind ZIP, comment null, then 1.dat found, size 1, comment String(10)=entry-note; JDK JarFile: comment null, 1.dat comment String(10)=entry-note data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

### Control · U41.3

Both return `outer` and resolve `1.dat`.

Starting from the original, set the archive comment to `outer`.

The writer explicitly supplied a nonempty archive comment.

Falsifier — Either revision returns null or discards part of the text.

Alternative implementation — Either revision returns null or discards part of the text.

Distinguishing public observation — Starting from the original, set the archive comment to `outer`. Both return `outer` and resolve `1.dat`.

Independent control — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "end record declares a comment of 5 bytes; Boot ZipContent: kind ZIP, comment String(5)=outer, then 1.dat found, size 1, comment null; JDK JarFile: comment String(5)=outer, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "end record declares a comment of 5 bytes; Boot ZipContent: kind ZIP, comment String(5)=outer, then 1.dat found, size 1, comment null; JDK JarFile: comment String(5)=outer, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

### Challenge · U41.4

Boot throws the wrapped EOF failure → Boot returns `null`. JDK returns `null` in both runs.

On the original file call `new NestedJarFile(file).getComment()` while open alongside the JDK reader.

A consumer using the JAR interface expects the same absence semantics as `JarFile`.

Falsifier — Only the direct ZIP view returns null on the merge.

Alternative implementation — The merge could return `null` from the direct ZIP view alone, or the JAR view could answer with the comment of the archive it is stored in. A container with a comment of its own tells the three answers apart.

Distinguishing public observation — Store the original archive unchanged as `lib/original.jar` in a container whose own comment is `container`, open it with `new NestedJarFile(container, "lib/original.jar")` while a JDK `JarFile` is open on the original file, and read `getComment()` and then `1.dat` through both.

Independent control — U41.3 — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "the stored entry equals the original file: true; original end record declares 0 bytes, container end record declares 9; Boot NestedJarFile(container, lib/original.jar): kind NESTED_ZIP, comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, data (1)=01; JDK JarFile(original): comment null, 1.dat comment null data (1)=01; JDK JarFile(container): comment String(9)=container"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "the stored entry equals the original file: true; original end record declares 0 bytes, container end record declares 9; Boot NestedJarFile(container, lib/original.jar): kind NESTED_ZIP, comment null, then 1.dat found, data (1)=01; JDK JarFile(original): comment null, 1.dat comment null data (1)=01; JDK JarFile(container): comment String(9)=container"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

### Variation · U41.5

Boot throws the wrapped EOF failure → Boot returns `null`. `1.dat` is read through the same view on both, and the JDK returns `null` for the container on both.

Write a container without an archive comment that holds a directory `classes/` with `1.dat` in it, and read `new NestedJarFile(container, "classes/").getComment()`.

An executable archive reads its own classes this way. A directory view takes the comment position and length of the archive that holds it, so an absent comment is the same read of zero bytes.

Falsifier — The directory view returns null on the parent, or fails on the merge.

Alternative implementation — The merge could cover archives and leave the view of a directory inside one on the old read, since that view is assembled by other code.

Distinguishing public observation — Write a container without an archive comment that holds a directory `classes/` with `1.dat` in it, and read `new NestedJarFile(container, "classes/").getComment()`. Boot throws the wrapped EOF failure → Boot returns `null`. `1.dat` is read through the same view on both, and the JDK returns `null` for the container on both.

Independent control — U41.3 — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "container end record declares 0 bytes; Boot NestedJarFile(container, classes/): kind NESTED_DIRECTORY, comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, data (1)=01; JDK JarFile(container): comment null, classes/1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "container end record declares 0 bytes; Boot NestedJarFile(container, classes/): kind NESTED_DIRECTORY, comment null, then 1.dat found, data (1)=01; JDK JarFile(container): comment null, classes/1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

### Challenge · U41.6

After `close()` both throw `IllegalStateException` with the message `Zip content closed`. The parent’s is caused by the `UncheckedIOException` of a `ClosedChannelException` → the merge’s has no cause. Opened again, the comment is the EOF failure → `null`.

Open the original file with `ZipContent.open`, close it, and call `getComment()` on the closed content. Then open the same path again and read the comment.

The class says content must not be used after `close()`, and the existing test expects this message for an archive that has a comment. The merge answers an absent comment without reading, so it has to check for a closed file itself.

Falsifier — The merge returns `null` from closed content, or the parent returns a value.

Alternative implementation — The merge could return `null` for an absent comment before looking at the file at all. Closed content would then answer as if it were open, for this one method.

Distinguishing public observation — Open the original file with `ZipContent.open`, close it, and call `getComment()` on the closed content. Then open the same path again and read the comment. After `close()` both throw `IllegalStateException` with the message `Zip content closed`. The parent’s is caused by the `UncheckedIOException` of a `ClosedChannelException` → the merge’s has no cause. Opened again, the comment is the EOF failure → `null`.

Independent control — U41.3 — The writer explicitly supplied a nonempty archive comment.

Independent control — U41.3

- **parent** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent after close(): throws java.lang.IllegalStateException(Zip content closed) caused by java.io.UncheckedIOException(java.nio.channels.ClosedChannelException) caused by java.nio.channels.ClosedChannelException(no message); opened again: comment throws java.io.UncheckedIOException(java.io.EOFException) caused by java.io.EOFException(no message), then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)
- **fix** · finite original JVM · matched. {"return": "end record declares a comment of 0 bytes; Boot ZipContent after close(): throws java.lang.IllegalStateException(Zip content closed); opened again: comment null, then 1.dat found, size 1, comment null; JDK JarFile: comment null, 1.dat comment null data (1)=01"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json)

## Preservation and coverage

Registered controls include U41.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.0 minutes after submission.

[`20261222-101238-boot-u41-u45-resourc-u41-8f947c20` job specification](../../../../../jobs/2026/12/22/20261222-101238-boot-u41-u45-resourc-u41-8f947c20.json)

[Execution record and original classpath](runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/execution.json)

examples/629-boot-nested-jar-stream-cursor/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, writes a small archive, stores it in a container and opens it with `NestedJarFile` beside a JDK `JarFile` on the inner file. What is kept is that arrangement: one archive written with the JDK alone, and two readers opened independently. What is read is the comment, where that example read a stream after a partial read, and an entry comment is added to tell it from the archive’s. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and bytes as hex. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
