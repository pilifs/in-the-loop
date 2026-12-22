# Proof Workflow review

Spring Boot #53040 · Read UTF-8 config tree text on a Latin-1 JVM

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U45.1 to U45.4 are the brief’s. Rows U45.5 to U45.7 were added by this run and registered with them, before any measurement. The observations are of `ConfigTreePropertySource` in the two pinned core/spring-boot archives (4.0.11-SNAPSHOT) with Spring Framework 7.0.12-SNAPSHOT on Temurin 17.0.21+9, in JVMs started with `-Dfile.encoding=ISO-8859-1`. Setup built the archives on Temurin 25.0.5+8 for release 17 and pinned the JDK 17 beside it (its J4); the caller is compiled and run on that JDK 17, which the brief asks for. Every answer begins with the release and the default charset that the JVM reports about itself, read before the file is written. The launcher option that starts a history with another default charset was added for this case (`fileEncoding` in runtime.json, commit 024a6d645a28). U45.7 runs the history of U45.1 on the same class path with the launcher’s usual UTF-8 default. The class path is the module’s runtime scope as setup recorded it. The snapshot dependencies are the files setup resolved, the same on both sides (its J10). No option is passed to the property source, so nothing is trimmed and the content is read once and kept. U45.5 binds through `Binder.get` on a `StandardEnvironment` that holds the tree in front of its own sources; `@ConfigurationProperties`, a `configtree:` import and a running application are outside the rows. U45.6 writes the file in ISO-8859-1: it records what the change means for a tree that was written in the JVM’s own charset, and says nothing about which encoding a tree should use. The landed test, which uses other text, ran at setup: it fails on the parent’s code under an ISO-8859-1 default and passes under UTF-8 (setup’s J8).

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e910a218832e`.** The original JVM observation was `{"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(5)=caf\\u00C3\\u00A9 code points U+0063 U+0061 U+0066 U+00C3 U+00A9; getInputStream() equals the file: true"}`.

**Landed revision `925a616daafe`.** The original JVM observation was `{"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; getInputStream() equals the file: true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/e910a218832e0ab547ac4d02c28b9a12524d4b83...925a616daafee1648e0b5d0da14a2b6fced85938) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/53040) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U45.1

Parent yields `cafÃ©` → merge yields `café`.

Read `toString()` on the value for `café`.

The two UTF-8 bytes for `é` decode separately as U+00C3 and U+00A9 under Latin-1. The source string fixes the intended text.

Falsifier — The merge returns five characters, substitutes a character or drops the accent.

Alternative implementation — The merge returns five characters, substitutes a character or drops the accent.

Distinguishing public observation — Read `toString()` on the value for `café`. Parent yields `cafÃ©` → merge yields `café`.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(5)=caf\\u00C3\\u00A9 code points U+0063 U+0061 U+0066 U+00C3 U+00A9; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Variation · U45.2

Parent yields three characters matching the Latin-1 decoding of the file → merge yields just U+20AC.

Change only the file text to `€`.

The UTF-8 encoding of the euro sign spans three bytes. Compare to the independently supplied one-character string.

Falsifier — The merged string has any other length or code point.

Alternative implementation — The merged string has any other length or code point.

Distinguishing public observation — Change only the file text to `€`. Parent yields three characters matching the Latin-1 decoding of the file → merge yields just U+20AC.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (3)=E2 82 AC; toString() gives String(3)=\\u00E2\\u0082\\u00AC code points U+00E2 U+0082 U+00AC; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (3)=E2 82 AC; toString() gives String(1)=\\u20AC code points U+20AC; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Control · U45.3

Both return exactly `cafe`.

Store only ASCII `cafe`.

All four characters share the same encoding in both charsets.

Falsifier — Either revision changes the spelling or adds whitespace.

Alternative implementation — Either revision changes the spelling or adds whitespace.

Distinguishing public observation — Store only ASCII `cafe`. Both return exactly `cafe`.

Independent control — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (4)=63 61 66 65; toString() gives String(4)=cafe code points U+0063 U+0061 U+0066 U+0065; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (4)=63 61 66 65; toString() gives String(4)=cafe code points U+0063 U+0061 U+0066 U+0065; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Challenge · U45.4

Parent reports 5 and U+00C3 → merge reports 4 and U+00E9. On both, the stream equals the original file byte for byte.

For `café`, follow the text read with `length()`, `charAt(3)` and a full read of `getInputStream()` on the same value.

A `CharSequence` must agree with its text. A separate UTF-8 reader over the original file distinguishes correct decoding from altered storage.

Falsifier — Text looks correct but the character access disagrees, or reading the value changes the stream content.

Alternative implementation — The merge could correct `toString()` and leave the other `CharSequence` methods on the old decoding, or could correct the text by storing other bytes. Reading the characters and the stream of one value tells these apart.

Distinguishing public observation — Write `café` as UTF-8, read the value’s text, and then read `length()`, `charAt(3)` and every byte of `getInputStream()` on the same value. Compare the bytes with the file, and the text with what a UTF-8 reader of the file gives.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(5)=caf\\u00C3\\u00A9 code points U+0063 U+0061 U+0066 U+00C3 U+00A9; length() 5; charAt(3) U+00C3; getInputStream() reads (5)=63 61 66 C3 A9, equal to the file: true; a UTF-8 reader of the file gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; length() 4; charAt(3) U+00E9; getInputStream() reads (5)=63 61 66 C3 A9, equal to the file: true; a UTF-8 reader of the file gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Variation · U45.5

As `String` the parent binds `cafÃ©` → the merge binds `café`. As `byte[]` both bind the five bytes of the file.

Put the tree of U45.1 in front of the sources of a `StandardEnvironment` and bind `label` with `Binder`, once as `String` and once as `byte[]`.

Boot’s binder is where an application reads a config tree. It converts the value to text with `toString()` and to bytes from the stream, which is why the value offers both.

Falsifier — The bound text is right on the parent or wrong on the merge, or the bytes differ from the file.

Alternative implementation — The direct read could differ from what an application gets: the binder could decode the bytes itself, with a charset of its own. The row follows the value to its first consumer in Boot.

Distinguishing public observation — Put the tree of U45.1 in front of the sources of a `StandardEnvironment` and bind `label` with `Binder`, once as `String` and once as `byte[]`. As `String` the parent binds `cafÃ©` → the merge binds `café`. As `byte[]` both bind the five bytes of the file.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; Binder binds label as String: String(5)=caf\\u00C3\\u00A9 code points U+0063 U+0061 U+0066 U+00C3 U+00A9; as byte[]: (5)=63 61 66 C3 A9, equal to the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (5)=63 61 66 C3 A9; Binder binds label as String: String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; as byte[]: (5)=63 61 66 C3 A9, equal to the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Challenge · U45.6

Parent yields `café` → merge yields `caf` followed by U+FFFD. On both, the stream equals the file.

Write `café` to the file in ISO-8859-1, four bytes ending in `E9`, and read `toString()`.

The parent decodes with the JVM’s default, which is the charset this file was written in. The merge decodes as UTF-8, where a lone `E9` is malformed, and Java replaces malformed input and does not fail.

Falsifier — The merge still returns `café`, or it throws.

Alternative implementation — The merge could be read as making every config tree read correctly. A tree written in the JVM’s own charset was read correctly before and is not afterwards, and nothing reports it.

Distinguishing public observation — Write `café` to the file in ISO-8859-1, four bytes ending in `E9`, and read `toString()`. Parent yields `café` → merge yields `caf` followed by U+FFFD. On both, the stream equals the file.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (4)=63 61 66 E9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset ISO-8859-1; the file holds (4)=63 61 66 E9; toString() gives String(4)=caf\\uFFFD code points U+0063 U+0061 U+0066 U+FFFD; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

### Variation · U45.7

Both yield `café`, four characters.

Run the history of U45.1 in a JVM whose default charset is UTF-8, on the same class path.

UTF-8 bytes decoded with a UTF-8 default are the text that was written, whichever revision decodes them.

Falsifier — The parent differs from the merge under a UTF-8 default.

Alternative implementation — The difference in U45.1 could come from the file or the caller and not from the default charset. Under the launcher’s usual UTF-8 default the two revisions agree, which is also why the landed test passed on the parent’s code at setup.

Distinguishing public observation — Run the history of U45.1 in a JVM whose default charset is UTF-8, on the same class path. Both yield `café`, four characters.

Independent control — U45.3 — All four characters share the same encoding in both charsets.

Independent control — U45.3

- **parent** · finite original JVM · matched. {"return": "JDK 17, default charset UTF-8; the file holds (5)=63 61 66 C3 A9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)
- **fix** · finite original JVM · matched. {"return": "JDK 17, default charset UTF-8; the file holds (5)=63 61 66 C3 A9; toString() gives String(4)=caf\\u00E9 code points U+0063 U+0061 U+0066 U+00E9; getInputStream() equals the file: true"} [Evidence](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/observations.json)

## Preservation and coverage

Registered controls include U45.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.1 minutes after submission.

[`20261222-101238-boot-u41-u45-resourc-u45-bf26f113` job specification](../../../../../jobs/2026/12/22/20261222-101238-boot-u41-u45-resourc-u45-bf26f113.json)

[Execution record and original classpath](runs/20261222-101238-boot-u41-u45-resourc-u45-bf26f113/execution.json)

examples/594-boot-config-tree-root-spelling/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names in EW-1, makes a temporary directory `cfg` with one file, constructs `ConfigTreePropertySource` on it and reads the property directly with `getProperty` and `getInputStream`. What is kept is that directory and that direct read. The directory is spelled one way throughout, which that example varied, and the text of the file varies, which it held fixed. The reads of `toString()`, `length()` and `charAt` are added. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and bytes as hex. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
