# Spring Boot U41–U45 · Archive, buildpack and configuration inputs

**All five merges did what the brief predicted, on every row. One row this run added shows a defect that #53002 leaves in place on both revisions: `toString()`, `hashCode()` and `equals` on a buildpack JSON projection never return.** The callers ran 32 histories on both original revisions: the brief's 20 rows and 12 that this run added and registered with them, before any measurement. All 64 observations matched the registered predictions. Twenty-two histories changed and ten stayed the same, five of them independent controls. Of the brief's 20 rows, 15 changed and five stayed the same. Nothing differed unexpectedly. One row of the brief could not be run as worded, U41.4, and ran through the public form of the same call.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U44.5 · A projection's `toString()`, `hashCode()` and `equals` never return](#u44--an-accessor-that-is-only-its-prefix) · `RC-6c3e89a91f` | None of the three returns a value: each ends in `NoClassDefFoundError` with `StackOverflowError` as its root cause. `getName()` then returns `Ada` | The same | A defect on both revisions, outside what #53002 changes. The handler answers a method of `Object` by invoking it on the proxy again. It has been there since the module was added in 2019. No upstream report was found. Assessed once: a breach on an interface for subclasses, reached by a legal subclass, pre-existing. A report is recommended for the user to decide on. |
| [U45.6 · A tree written in the JVM's own charset reads differently](#u45--utf-8-text-of-a-config-tree-on-a-latin-1-jvm) | `café` | `caf` and U+FFFD | The other side of the same change. On a JVM whose default is ISO-8859-1, a file written in ISO-8859-1 was read as written before #53040. After it the non-ASCII character is replaced, and nothing fails. Predicted, and no defect: the merge states that config tree text is UTF-8. |
| [U41.4 · The brief's call is not public](#u41--an-absent-archive-comment) | — | — | `new NestedJarFile(file)` is package-private at both pins. The row ran through the public constructor on a container that stores the original bytes. A disagreement with the brief's scenario, not with its prediction. |

The brief's objective asks to observe the content or the failure where it first reaches a consumer.

- **An absent JAR comment (U41).** After #52508 `getComment()` returns `null` through Boot's ZIP view, through `NestedJarFile` on a stored archive and through `NestedJarFile` on a directory of an archive. Before, each threw `UncheckedIOException` caused by `EOFException`. The JDK's `JarFile` returns `null` for the same bytes on both.
- **An oversized input (U42).** After #50382 `Content.of(File)` refuses a length past the `int` range and names the full count. Before, the length was narrowed: 2147483648 failed as a negative size, 4294967296 became empty content, and 4294967303 became content of 7 bytes. A real file of that length then failed in the tar writer, the first consumer, with a message about 7 bytes.
- **A borderline image name (U43).** After #52828 both parsers accept a run of three hyphens and refuse `..` and `._`. Before, both did the opposite. The name of a jar file reaches the buildpack parser the same way.
- **A nameless projection method (U44).** After #53002 `get()` and `is()` throw `IllegalStateException` with `Missing name` when they are invoked. Before, they threw `StringIndexOutOfBoundsException`. Creating the projection succeeds on both, and it stays usable after the failure.
- **A file in another encoding than the JVM's default (U45).** After #53040 the text of a UTF-8 file is the same on a JVM whose default is ISO-8859-1 as on one whose default is UTF-8. Before, each byte became a character. `Binder`, the first consumer in Boot, gets the same text as the direct read, and gets the file's bytes unchanged on both.

The brief also asks which behaviour changed as intended, which stayed fixed and which differed unexpectedly.

- **Changed as intended:** 20 rows. The brief's U41.1, U41.2, U41.4, U42.1, U42.2, U42.4, U43.1, U43.2, U43.4, U44.1, U44.2, U44.4, U45.1, U45.2 and U45.4, and the added U41.5, U42.5, U43.5, U43.7 and U45.5.
- **Changed as predicted, and not what the change was for:** two rows, the added U41.6 and U45.6.
- **Stayed fixed:** ten rows. The five controls, and the added U42.6, U43.6, U44.5, U44.6 and U45.7. U44.5 is a defect that stayed.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 32 rows on both sides. Each row is one history on named inputs, and says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table marks its unchanged control. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

Every row runs in a JVM of its own on files it writes into its own temporary folder. No Docker daemon, registry, server or network takes part.

## U41 · An absent archive comment

[#52508 review](../../verification/projects/spring-projects/spring-boot/52508/fc1dc39b342644ada72cc43f39ad7abde976ac67-099ddaebbc753f9a6a713019965e1b88220b4b5d/review.md) · `fc1dc39b3426` → `099ddaebbc75` · [Plan](../../verification/projects/spring-projects/spring-boot/52508/fc1dc39b342644ada72cc43f39ad7abde976ac67-099ddaebbc753f9a6a713019965e1b88220b4b5d/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52508/fc1dc39b342644ada72cc43f39ad7abde976ac67-099ddaebbc753f9a6a713019965e1b88220b4b5d/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52508/fc1dc39b342644ada72cc43f39ad7abde976ac67-099ddaebbc753f9a6a713019965e1b88220b4b5d/runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52508/fc1dc39b342644ada72cc43f39ad7abde976ac67-099ddaebbc753f9a6a713019965e1b88220b4b5d/runs/20261222-101238-boot-u41-u45-resourc-u41-8f947c20/runtime.json)

Each row writes its archive with the JDK alone: a `JarOutputStream` without a manifest that writes `1.dat` with one data byte, as the brief asks. The caller reads from the bytes how long a comment the end record declares, opens Boot's reader and a JDK `JarFile` on the same file at the same time, reads the comment through both and then reads `1.dat` through both.

| Row | History | Parent | Landing |
|---|---|---|---|
| U41.1 | No comment. `ZipContent.open(path).getComment()` | `UncheckedIOException` caused by `EOFException`. `1.dat` is found afterwards | `null`. `1.dat` is found afterwards |
| U41.2 | Only the entry has a comment, `entry-note` | The same failure. The entry's comment reads `entry-note` through Boot and through the JDK | `null`. The entry's comment reads `entry-note` through both |
| U41.3 · Control | The archive comment is `outer` | `outer`, and the end record declares 5 bytes | The same |
| U41.4 | The original archive stored in a container whose comment is `container`, read with `new NestedJarFile(container, "lib/original.jar")` | The same failure. `1.dat` is read through the JAR view afterwards | `null`, and not `container`. `1.dat` is read |
| U41.5 · added | A directory `classes/` of a container without a comment, read with `new NestedJarFile(container, "classes/")` | The same failure | `null` |
| U41.6 · added | `getComment()` after `close()`, and again after the path is opened again | `IllegalStateException`, `Zip content closed`, caused by `UncheckedIOException` and `ClosedChannelException`. Opened again: the EOF failure | `IllegalStateException`, `Zip content closed`, with no cause. Opened again: `null` |

The caller reads from the bytes that the end record declares a comment of 0 bytes in U41.1 and U41.2 and of 5 bytes in U41.3. On the parent every read of a comment of length zero fails, whichever view it comes through: the direct ZIP view (U41.1), the JAR view of a stored archive (U41.4) and the JAR view of a directory (U41.5). On the landing each returns `null`, which is what the JDK's `JarFile` returns for the same bytes on both builds. The entry's own comment is unaffected: Boot reads `entry-note` on both builds, so a comment elsewhere in the archive neither causes nor hides the failure (U41.2). In U41.4 the container's own comment is `container`, which the JDK reads from it, and the landing still answers `null` for the archive stored inside. The JAR view answers for its own archive and not for the one that holds it.

U41.4 differs from the brief's wording in one point. The brief calls `new NestedJarFile(file)` on the original file. That constructor is package-private at both pins, so no caller outside Boot's package can make the call. The row uses the public `NestedJarFile(File, String)` on a container that stores the original file byte for byte, which the caller checks, with the JDK's reader open on the original file at the same time. The one-argument form is what the landed test `jarGetCommentWhenHasNoCommentAlignsWithJdkJar` uses from inside Boot's package. At setup it passed on the landing and failed on the parent's code.

U41.6 asks what the new early return does to closed content. Both builds throw `IllegalStateException` with the message `Zip content closed`. On the parent that exception wraps the failed read. On the landing nothing was read, so it has no cause. A caller that inspects the cause sees a difference, and one that reads the type and the message does not. Opened again, the same path gives the EOF failure on the parent and `null` on the landing.

**Scope and reuse.** [`examples/629-boot-nested-jar-stream-cursor`](../../examples/629-boot-nested-jar-stream-cursor/caller/PublicCaller.java), as of `6b3d80f838e6`, is the fixture the brief names. It writes a small archive, stores it in a container and opens it with `NestedJarFile` beside a JDK `JarFile` on the inner file. That arrangement is kept: one archive written with the JDK alone and two readers opened independently. What is read is the comment, where that example read a stream after a partial read, and the entry comment is added. No observation or verdict of it was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`, here and in the four other cases. The observations are of `ZipContent` and `NestedJarFile` in the two pinned `loader/spring-boot-loader` archives, 4.0.10-SNAPSHOT, on Temurin 25.0.5+8. The loader's jar is the whole class path besides the caller. An archive written with an empty comment has the bytes of one written with none, which a check with the JDK alone confirmed, so the two are one input. A `jar:nested:` URL, a launched application, a ZIP64 archive, an archive with bytes in front of it and a signed archive are outside the rows.

## U42 · A file length beyond the `int` range

[#50382 review](../../verification/projects/spring-projects/spring-boot/50382/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3-f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/review.md) · `0ecdaa659e8e` → `f6ef0c1f69ae` · [Plan](../../verification/projects/spring-projects/spring-boot/50382/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3-f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50382/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3-f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50382/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3-f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50382/0ecdaa659e8ee465b30ec950f2ca59a8f75380e3-f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/runs/20261222-101238-boot-u41-u45-resourc-u42-b05e78c7/runtime.json)

In rows U42.1 to U42.4 the file is a subclass of `java.io.File` that overrides `length()` alone, as the brief asks. No file exists and nothing is opened. The caller prints the `long` it supplied and what that narrows to, beside what `Content.of(file)` did.

| Row | History | Parent | Landing |
|---|---|---|---|
| U42.1 | `length()` gives 2147483648, which narrows to −2147483648 | `IllegalArgumentException`: `'size' must not be negative` | `IllegalStateException`: `'file' is too large (2147483648 bytes) to be used as content` |
| U42.2 | 4294967296, which narrows to 0 | Content with `size() == 0` | `IllegalStateException` naming 4294967296 bytes |
| U42.3 · Control | 2147483647, the largest `int` | Content with `size() == 2147483647` | The same |
| U42.4 | 7, then 4294967303, which narrows to 7. A consumer records each `size()` | Both are accepted. The consumer holds `[7, 7]` | The second is refused, naming 4294967303 bytes. The consumer holds `[7]` |
| U42.5 · added | A real sparse file of 4294967303 bytes behind a plain `java.io.File`, handed to the module's tar layout | Content with `size() == 7`. `TarArchive.writeTo` throws `IOException`: `Request to write '8192' bytes exceeds size in header of '7' bytes for entry 'payload'` | `IllegalStateException` naming 4294967303 bytes. No layout is written |
| U42.6 · added | A real file of 7 bytes through the same tar layout | Content with `size() == 7`. The archive read back holds one entry of 7 bytes with the file's bytes | The same |

The parent narrows the length to an `int` before it looks at it, and what follows depends on the low 32 bits: a negative value is refused with a message about a negative size (U42.1), zero is accepted as empty content (U42.2), and a small positive value is accepted as a small file (U42.4). The landing compares the `long` with the largest `int` first and names the full count in all three. The boundary itself is unchanged (U42.3).

U42.5 and U42.6 follow the content to its first consumer in the module, the tar layout that the buildpack classes hand file content to. The file there is real and the `File` is plain, so the length is the file system's and no method is overridden. On the parent the entry is declared with 7 bytes and Commons Compress refuses the first block of the copy, so `writeTo` fails with a message about 7 bytes that says nothing of the file's real size. On the landing the failure comes at `Content.of` and names 4294967303 bytes. The same consumer writes a real file of 7 bytes correctly on both builds, so the failure in U42.5 comes from the size and not from the fixture (U42.6).

**Scope and reuse.** [`examples/628-boot-inspected-content-slice`](../../examples/628-boot-inspected-content-slice/caller/PublicCaller.java), as of `6b3d80f838e6`, is the fixture the brief names. It makes content with `InspectedContent`, reads back `size()` and writes the content through `TarArchive.of` into an archive that it reads again with Commons Compress. The reading of `size()` is kept, and in U42.5 and U42.6 so is that tar layout as the consumer. The content comes from `Content.of(File)` here. No observation or verdict of it was reused. The observations are of `Content.of(File)` in the two pinned `spring-boot-buildpack-platform` archives of the 3.5.x line, 3.5.15-SNAPSHOT, with Spring Framework 6.2.18 and Commons Compress 1.27.1 on Temurin 17.0.21+9. The sparse file's length is set with `RandomAccessFile.setLength`, so no data block is allocated. The 8192 bytes in the parent's message are the buffer of `InputStream.transferTo` on JDK 17. The change to `LogUpdateEvent` in the same pull request is outside the rows, as the brief says.

## U43 · Separators in a repository name

[#52828 review](../../verification/projects/spring-projects/spring-boot/52828/095685d86c7e268ba3d2175df1001b8f406b25e4-68f823ceabc77d1786ec0ff416bb128dc13ce93b/review.md) · `095685d86c7e` → `68f823ceabc7` · [Plan](../../verification/projects/spring-projects/spring-boot/52828/095685d86c7e268ba3d2175df1001b8f406b25e4-68f823ceabc77d1786ec0ff416bb128dc13ce93b/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52828/095685d86c7e268ba3d2175df1001b8f406b25e4-68f823ceabc77d1786ec0ff416bb128dc13ce93b/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52828/095685d86c7e268ba3d2175df1001b8f406b25e4-68f823ceabc77d1786ec0ff416bb128dc13ce93b/runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52828/095685d86c7e268ba3d2175df1001b8f406b25e4-68f823ceabc77d1786ec0ff416bb128dc13ce93b/runs/20261222-101238-boot-u41-u45-resourc-u43-946abdcd/runtime.json)

Each row gives one string to `ImageReference.of(String)` of the buildpack platform and of Docker Compose support, in one JVM. A successful parse is recorded as what it renders to and its four fields. A failed parse is recorded by its exception type.

| Row | Input | Parent, both parsers | Landing, both parsers |
|---|---|---|---|
| U43.1 | `team/my---app:1.0` | `IllegalArgumentException` | `docker.io/team/my---app:1.0` with `(docker.io, team/my---app, 1.0, null)` |
| U43.2 | `team/my..app:1.0` | `docker.io/team/my..app:1.0` | `IllegalArgumentException` |
| U43.3 · Control | `team/my__app:1.0` | `docker.io/team/my__app:1.0` with `(docker.io, team/my__app, 1.0, null)` | The same |
| U43.4 | `registry.example:5000/team/my---app:1.0`, and each rendering given to the other parser | Both throw, so there is nothing to hand over | All four results render the input and have `(registry.example:5000, team/my---app, 1.0, null)` |
| U43.5 · added | `team/my._app:1.0` | `docker.io/team/my._app:1.0` | `IllegalArgumentException` |
| U43.6 · added | `team/my--app:1.0` | `docker.io/team/my--app:1.0` | The same |
| U43.7 · added | `ImageReference.forJarFile` for `my---app-1.0.jar`, buildpack module alone | `IllegalArgumentException` | `docker.io/library/my---app:1.0` with `(docker.io, library/my---app, 1.0, null)` |

The parent's rule took one or two separator characters of any kind between two segments. That admitted `..` and `._`, which the distribution grammar refuses, and refused a run of three hyphens, which it allows. The landing takes a dot, one or two underscores, or a run of hyphens. The two parsers gave the same answer in every row on both builds. U43.6 places the parent's limit: two hyphens were accepted before, and three were not. The double underscore is accepted throughout (U43.3).

In U43.4 the port stays with the registry and the last colon introduces the tag. On the landing all four results have the domain `registry.example:5000`, the name `team/my---app`, the tag `1.0` and a null digest, and each parser reads the other's rendering back to the same fields. The registered prediction gives the fields from the input, so two parsers that agreed on something else would not have matched it.

U43.7 reaches the same grammar through a second public entry of the buildpack module. `forJarFile` takes the name in front of the version from the file name, so a jar named `my---app-1.0.jar` gets no image reference on the parent and `docker.io/library/my---app:1.0` on the landing.

**Scope and reuse.** [`examples/647-boot-buildpack-cache-selection`](../../examples/647-boot-buildpack-cache-selection/README.md), as of `c998f984f008`, is the fixture the brief names for U43 and U44. It holds the record of a comparison of the buildpack builder against a recording Docker API and no caller source of its own. What is taken from it is the wiring: the buildpack platform module on the class path with its own dependencies and no Docker daemon. The Compose module is added as a second consumer. No file, observation or verdict of it was reused. The observations are of the two pinned archives of `buildpack/spring-boot-buildpack-platform` and of `core/spring-boot-docker-compose`, 4.0.11-SNAPSHOT, with Spring Framework 7.0.11 on Temurin 25.0.5+8. The class path is the runtime scope of the first module followed by that of the second, so each changed `Regex` class loads from its own module's jar, which the launcher checks. The messages of the failed parses are not compared. Digests, upper-case names, a separator at the start or end of a name and the callers of the two parsers inside Boot are outside the rows.

## U44 · An accessor that is only its prefix

[#53002 review](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/review.md) · `d93dbb17cbff` → `e27cc0d10a1d` · [Plan](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/runs/20261222-101238-boot-u41-u45-resourc-u44-466b6a9e/runtime.json) · [Notes on U44.5](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md)

The caller's `MappedObject` subclass has a `JsonNode` constructor and two wrappers, as the brief asks, and projects `{"person":{"name":"Ada"}}` onto a public interface with `get()`, `is()` and `getName()`. Every row first checks that a proxy came back.

| Row | History | Parent | Landing |
|---|---|---|---|
| U44.1 | `get()` on a new projection | `StringIndexOutOfBoundsException`: `Index 0 out of bounds for length 0` | `IllegalStateException`: `Missing name` |
| U44.2 | `is()` on a new projection | The same `StringIndexOutOfBoundsException` | `IllegalStateException`: `Missing name` |
| U44.3 · Control | `getName()` on an unused projection | `Ada` | The same |
| U44.4 | `get()`, then `getName()` twice on the same proxy | The index exception, then `Ada` twice. A separate Jackson mapper reads `Ada` | `Missing name`, then `Ada` twice. The separate mapper reads `Ada` |
| U44.5 · added | `toString()`, `hashCode()` and `equals` with itself, then `getName()` | None of the three returns a value: each ends in `NoClassDefFoundError` with `StackOverflowError` as its root cause. `getName()` then returns `Ada` | The same |
| U44.6 · added | `isActive()` with `"active":true` in the person | `true` | The same |

Creating the projection succeeds on both builds in every row, so the name is checked when a method is invoked and not when the projection is made. Both prefixes behave alike: with the prefix removed nothing is left, and the parent goes on to read the first character of an empty name. A failed call leaves the projection usable: the two reads that follow return `Ada`, which is what a separate Jackson mapper reads from the same text (U44.4). `isActive()` shows that the second prefix works when a name follows it, as U44.3 shows for the first (U44.6).

U44.5 is outside what #53002 changes. The handler answers a method that `Object` declares by invoking it on the proxy again, which returns to the same statement until the stack of the thread is exhausted. On both builds each of the three calls ended in `NoClassDefFoundError` with `StackOverflowError` as its root cause. The row predicted that no value comes back and that `getName()` works afterwards, and both held. The error type was recorded and not predicted, since it depends on what the JVM had loaded: in a check with the JDK alone, a handler with that one branch left `java.lang.reflect.UndeclaredThrowableException` uninitialized, which is where such a `NoClassDefFoundError` comes from. The statement has been in the class since the module was added on 1 November 2019, and the default branch had it on 22 December 2026, read and not run. [The notes](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md) have the reproduction, the reading for and against a defect, who can reach it and the upstream search.

**Scope and reuse.** The fixture the brief names is [`examples/647-boot-buildpack-cache-selection`](../../examples/647-boot-buildpack-cache-selection/README.md), as under U43: the wiring of the buildpack module with its own Jackson and Spring Core is what is taken from it, and nothing else. The projection interfaces and the subclass are this caller's. The observations are of `MappedObject` and its invocation handler in the two pinned `buildpack/spring-boot-buildpack-platform` archives, 4.0.11-SNAPSHOT, with Jackson 3.1.9 and Spring Framework 7.0.11 on Temurin 25.0.5+8. The subclass is in the unnamed package and uses the protected constructor, `of` and `valueAt` alone. The text of the parent's exception is the JDK's. Boot's own projections, a method with parameters and a default method are outside the rows.

## U45 · UTF-8 text of a config tree on a Latin-1 JVM

[#53040 review](../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/review.md) · `e910a218832e` → `925a616daafe` · [Plan](../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/53040/e910a218832e0ab547ac4d02c28b9a12524d4b83-925a616daafee1648e0b5d0da14a2b6fced85938/runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/runtime.json)

Every answer begins with what the JVM reports about itself, read before the file is written: `JDK 17, default charset ISO-8859-1` for U45.1 to U45.6 and `JDK 17, default charset UTF-8` for U45.7. The caller writes the text to `label` in a new directory, constructs `new ConfigTreePropertySource("tree", directory)` and reads `getProperty("label")`. Text is recorded by its UTF-16 code units, so no console encoding takes part.

| Row | History | Parent | Landing |
|---|---|---|---|
| U45.1 | `café` as UTF-8, bytes `63 61 66 C3 A9`. `toString()` | Five characters, ending U+00C3 U+00A9 | Four characters, ending U+00E9 |
| U45.2 | `€` as UTF-8, bytes `E2 82 AC` | Three characters: U+00E2 U+0082 U+00AC | One character: U+20AC |
| U45.3 · Control | `cafe` | `cafe` | The same |
| U45.4 | `café`: `toString()`, then `length()`, `charAt(3)` and the whole stream of the same value | `length()` 5, `charAt(3)` U+00C3. The stream is the file's five bytes | `length()` 4, `charAt(3)` U+00E9. The stream is the file's five bytes |
| U45.5 · added | `Binder` on an environment that holds the tree, as `String` and as `byte[]` | `String` of five characters, as in U45.1. `byte[]` is the file's five bytes | `String` of four characters. `byte[]` is the file's five bytes |
| U45.6 · added | `café` written in ISO-8859-1, bytes `63 61 66 E9` | `café`, four characters | `caf` and U+FFFD |
| U45.7 · added | The history of U45.1 in a JVM whose default is UTF-8 | `café`, four characters | The same |

On the parent each byte of the file becomes one character, which is the ISO-8859-1 decoding: five characters for `café` and three for `€`. On the landing the text is the text that was written. ASCII is the same in both charsets and on both builds (U45.3).

U45.4 reads one value four ways. `length()` and `charAt(3)` agree with `toString()` on each build, and the stream is the file's five bytes on both, read after the text. The landing therefore corrects the decoding and stores nothing else. A UTF-8 reader of the file gives the four characters that the landing gives.

U45.5 follows the value into `Binder`, the first consumer in Boot. As a `String` it binds the text of the direct read on each build, and as `byte[]` it binds the file's bytes on both.

U45.6 is the other side of the change. A file written in ISO-8859-1 was read as written on this JVM before the merge. After it the lone byte `E9` is malformed UTF-8 and becomes U+FFFD, and nothing fails. The merge treats config tree text as UTF-8, so this is what it means, and it is recorded here because a tree in the platform's charset changes its text without an error when an application takes the change.

U45.7 is why the launcher option was needed. Under a UTF-8 default the two builds agree, which is also why the landed test passed on the parent's code in setup's ordinary run and failed in its run with an ISO-8859-1 default.

**Scope and reuse.** [`examples/594-boot-config-tree-root-spelling`](../../examples/594-boot-config-tree-root-spelling/caller/PublicCaller.java), as of `6b3d80f838e6`, is the fixture the brief names in EW-1. It makes a temporary directory `cfg` with one file, constructs `ConfigTreePropertySource` on it and reads the property directly with `getProperty` and `getInputStream`. That directory and that direct read are kept. The directory is spelled one way throughout, which that example varied, and the text of the file varies, which it held fixed. The reads of `toString()`, `length()` and `charAt` are added. No observation or verdict of it was reused. The observations are of `ConfigTreePropertySource` in the two pinned `core/spring-boot` archives, 4.0.11-SNAPSHOT, with Spring Framework 7.0.12-SNAPSHOT on Temurin 17.0.21+9. Setup built the archives on Temurin 25.0.5+8 for release 17 and pinned the JDK 17 beside it. No option is passed to the property source, so nothing is trimmed. `@ConfigurationProperties`, a `configtree:` import and a running application are outside the rows.

## Inputs and limits

[Commission](../../briefs/accepted/boot-u41-u45-resources.md) · [Ordered comparisons](../../verification/project-submissions/e8ec25f4bc4a8ae41db4e8149882afe52669a305a9c26dca1ae71652fa531fe9/9e2def182b79078617ac243dce201aa25c80e6ca3d53298af1ef1628f3c464b4.json) · [Setup](../../verification/setups/boot-u41-u45-resources/setup-record.md) · [Input lock](../../verification/setups/boot-u41-u45-resources/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u41-u45-resources/observations.manifest.json) · [Job history](../../verification/batches/boot-u41-u45-resources-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. Registration checked each parent as the first parent of its landing in the local mirror. Setup had made every case ready on 22 December with the task `landed-tests`, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) names JDK 25 for the build. U42 is on the 3.5.x line, whose wrapper names Gradle 8.14.4, which does not run on Java 25, so setup built and tested it on Temurin 17.0.21+9 (its J3), and its caller was compiled and run on the same JDK. U41, U43 and U44 ran on Temurin 25.0.5+8. U45 was built on 25 and observed on 17: its plan names the two JDKs by role, and the handoff took the JDK 17 that setup had pinned as a tool of the case (its J4).

The second commit of this run, `024a6d645a28`, lets a caller's deployment name the default charset its histories start with. Until then the launcher started every history with `-Dfile.encoding=UTF-8`, under which the two revisions of U45 agree. The option has a test in which two deployments on one class path answer `UTF-8` and `ISO-8859-1` from inside their JVMs, and the [project proof guide](../project-proof.md) describes it. U45 registers both deployments, and its run record names the option.

| Case | Module | Build JDK | Caller JDK | Tests setup executed | Landed tests transplanted onto the parent | Launch entries a side | Changed class files |
|---|---|---|---|---:|---|---:|---:|
| U41 | `loader/spring-boot-loader` | 25 | 25 | 146 | 74, of which 2 fail | 1 | 6 |
| U42 | `spring-boot-project/spring-boot-tools/spring-boot-buildpack-platform` | 17 | 17 | 20 | 11, of which 2 fail. One of the two is the log event test, outside the claim | 20 | 4 |
| U43 | `buildpack/spring-boot-buildpack-platform` and `core/spring-boot-docker-compose` | 25 | 25 | 114 | 67, of which 8 fail | 29 | 2 |
| U44 | `buildpack/spring-boot-buildpack-platform` | 25 | 25 | 17 | 9, of which 1 fails | 20 | 1 |
| U45 | `core/spring-boot` | 25 | 17 | 53 | 27, none fails. Under an ISO-8859-1 default, setup's sixth case, 1 of the 27 fails | 34, in each of two deployments | 4 |
| **Total** | | | | **350** | | **104** | **17** |

In U41 to U44 the transplant failures are the upstream regressions for the change, so each of those pairs has an upstream test that tells its two builds apart. U45's landed test passes on the parent's code under the build's UTF-8 setting and fails under an ISO-8859-1 default, which setup ran as a sixth case on the same pins (its J5 and J8). The rows here go beyond those tests: the entry comment, the stored archive, the directory and the closed content; the three other lengths, the consumer and the real file; the registry with a port, the round trip and the jar file name; `is()`, the recovery and the methods of `Object`; the euro sign, the characters, the stream, the binder and the file in the other charset. Of 1,804 members across the six archive pairs, 17 class files changed and none was added or removed. In U41 all six, and in U45 all four, are the class of the one changed source file and its nested classes. In U42 two of the four belong to `LogUpdateEvent`, which the rows leave out. U43 has one changed class in each of its two modules. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `356682fc7c57` precede measurement. Each job took the archives setup had built and kept and rebuilt nothing. It compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new JVM for each row and side with a 256 MB heap and its own temporary folder.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| U41 | `20261222-101238-boot-u41-u45-resourc-u41-8f947c20` | `c3bb3ca90db6c1bcde7604adab3dd4e2cff5a9580e2858b1fb000dfa3e13eb3d` | 3.5 s | 45.6 s | 50 s | 148 MiB |
| U42 | `20261222-101238-boot-u41-u45-resourc-u42-b05e78c7` | `d6b970536890cc05f47745b4e89696c23813b64947458ec4c258a2a6318c0039` | 3.2 s | 44.6 s | 48 s | 158 MiB |
| U43 | `20261222-101238-boot-u41-u45-resourc-u43-946abdcd` | `348eef872f9be828e5b77b3fc3ede5d490949bec268a56e27b8bd1e51bfd5ee3` | 2.4 s | 49.9 s | 53 s | 176 MiB |
| U44 | `20261222-101238-boot-u41-u45-resourc-u44-466b6a9e` | `5c4b78e7990d7e852b06334cedcc786dcd080884dd2d92490d2ca4eb615c90f3` | 5.9 s | 45.7 s | 52 s | 172 MiB |
| U45 | `20261222-101238-boot-u41-u45-resourc-u45-bf26f113` | `3e6e5ec2177b453bfe41702ab37411eabf76ad39e712997cfc3eab261d3d0cec` | 6.4 s | 48.6 s | 56 s | 203 MiB |
| **Total** | | | **21.4 s** | **234.4 s** | **259 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, each measured on the runner's clock. All five jobs passed on their first attempt, and the watcher collected them in `8d76e93815b8`. By the receipts they started 93 to 95 seconds after they were written to the queue. The job generator's estimate of 6 GiB a job was 30 to 41 times the peak.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 64 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal, and for U44.5 every registered fragment is in the return on both sides. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** Of the 276 ordered launch entries of the five jobs, 274 have the names and the digests setup recorded. The other two are U42's own archive on each side: the archive setup kept has other container bytes than the digest in its receipt, and the job bound it entry by entry, with the same member names and member contents and no changed class. That is the 3.5.x build writing the same entries into archives of different bytes, as earlier batches on that line found. The launcher checks from each JVM's class-loading log that every named provider class came from its registered entry: Boot's changed class from the pinned archive at position 0, the Compose parser and its `Regex` from position 1, and `TarArchiveOutputStream`, `JsonNode` and `StandardEnvironment` from their own archives.
- **What differs between the two sides.** Within each pair the changed module's archive differs in its entries, at position 0 and in U43 also at position 1, and no other archive differs at all. Every dependency and every sibling archive is the same bytes in the same position on both sides. U45's two deployments have one class path.
- **Callers that compile on both sides.** Before registration all five callers compiled against the landing's and the parent's class paths, U42 and U45 on Temurin 17.0.21+9 and the others on 25.0.5+8. No caller was run on a pinned archive outside the jobs.
- **Fixtures checked with the JDK alone.** Before registration a program with no Boot class on its class path wrote the archives of U41 and read them with the JDK's `JarFile`, made the sparse file of U42 and read its length, and decoded the bytes of U45 with the default charset of a JDK 17 started with `-Dfile.encoding=ISO-8859-1`. A second one ran a handler that invokes a method of `Object` on its own proxy, which is how the outcome of U44.5 came to be predicted in part.
- **Predictions from the sources.** Every predicted value was derived before registration from the pinned Boot sources and from the class files of the pinned archives: Commons Compress 1.27.1, Spring Framework 6.2.18, 7.0.11 and 7.0.12-SNAPSHOT, and Jackson 3.1.9. The missing cause of U41.6, the tar writer's message in U42.5, the jar file name of U43.7 and the replacement character of U45.6 came from that reading and were not in the brief.
- **Staging again.** The five reviews were staged after collection and again after the commit that added the evidence notes. The `review.md` and `review.json` of U41, U42, U43 and U45 kept their digests. U44's changed once, in one way, as intended: it gained its link to the notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. U42 and U44 change one comparison each, and U45 one argument: the rows observe each side of those on named values, and a proof would restate the changed line. U43 is the one case with a domain worth a checker: the claim *the new separator rule accepts exactly the strings the distribution grammar accepts* is about two regular languages, and the rows sample seven strings of it. Deciding it needs the two patterns as automata and an equivalence check, which is a different tool from the bounded model checker this repository runs on Java, and the landed tests already sample ten strings on each parser. U41's claim depends on file positions in the loader's data blocks, where a proof under a stand-in for the file would be a proof about the stand-in.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `8d76e93815b8` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U41 | `db255ff2666b742d2c3a7ade4a185228b7ae487e4ddea5db6e039077240a0c41` | `7b3d373348c1de04c20061e594e34fb1243c87c66dd74c4fe9884cddebb2f377` |
| U42 | `d832ebfc58e68dedf577d23170f4ff121b52efc59d3b7d5bd09bdae980e1dedc` | `8aa3ad736a9cd70d94a51f06b23a6f2f9c90f41f8ee31aff7d9df44dc789a82e` |
| U43 | `10e25c75c935446dcf1f0e76f86d5b2b0e6c7c3a51a88d14d0c0e9f29181ef7b` | `3533d974643756e6e611c06723f77a4d1ac4be9d0a85d6e8f2ddeafa8990bdfa` |
| U44 | `4702003d31f799b0c50bc4a90bf03c191d9d885aa1cc973cf18c7fbaba508952` | `ff2eda61877c28f8dd686efedf2073b7b0dfeedd21b568714790014766ac7875` |
| U45 | `ba97abbaf245d418d72bb7d55adfd44605ad352ad279600eaaf64ccafdc8264b` | `6f474ba167b35817ae5c6a2e918ad139c530dbf49a7ffe8a47e1fdc809fbbcf4` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/e8ec25f4bc4a8ae41db4e8149882afe52669a305a9c26dca1ae71652fa531fe9/9e2def182b79078617ac243dce201aa25c80e6ca3d53298af1ef1628f3c464b4.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes the five reviews.
- **The assessment.** The preview validated against the prepared case, and the frozen request is in the private cache for the watcher to record from integration after this evidence lands, with `python3 llm-dlc/tools/review_candidates.py record FILE`.

  | Candidate | Decision | Frozen request |
  |---|---|---|
  | `RC-6c3e89a91f` · U44.5 | Reviewed. A breach on an interface for subclasses, impact demonstrated by a legal subclass, pre-existing, no upstream match. A report is recommended | `~/.cache/in-the-loop/u41-u45/confirmation/U44-RC-6c3e89a91f/request.json` |

- **A choice for the user.** U44.5 is recommended as a bug report of small weight: the failure is certain and the repair is local, and nothing in Boot itself was seen to depend on the three methods. The reproduction, both readings and the search are in [the notes](../../verification/projects/spring-projects/spring-boot/53002/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd-e27cc0d10a1d2ae929429e8c0b690a74c4229078/evidence-notes.md). No issue text was drafted, since a draft needs a public link to these results, which exists only after publication. An agent files nothing.
- **The brief's U41.4.** The row names a constructor that is not public. The brief's owner may want to reword it to the two-argument constructor, which is what ran.
- **The launcher option.** The change that lets a deployment name its default charset is shared code under `examples/tools/targets/`, with its test and its guide paragraph. It is small, and it is the reviewer's to judge with the rest of this line.
- **Checks nobody ran.** A `jar:nested:` URL connection for U41, a buildpack directory with a file past 2 GiB through the builder for U42, a compose file with such an image name through Docker Compose support for U43, the projections Boot's own builder metadata creates for U44, and a `configtree:` import in a started application for U45. Each needs its own setup and a successor assessment, outside these five comparisons.
- **Scratch.** The allocation `d5c4eca45095978d38f78970b1f6137e` under `/srv/in-the-loop/proof-data/scratch/boot-u41-u45-resources/` is not released. It holds the scripts that wrote the plans, laid out the class paths for the compile check, ran the checks with the JDK alone and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 20 rows of the brief, and for the 12 rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. There is one disagreement with the brief's scenario: U41.4 names a constructor that is not public, and the row ran through the public one on the same bytes. One added row matched the prediction of a defect on both revisions and is investigated once. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs or untested inputs, and none involves a Docker daemon, a registry, a server or a network. Later repairs and every other change after the five landings stay outside these comparisons.
