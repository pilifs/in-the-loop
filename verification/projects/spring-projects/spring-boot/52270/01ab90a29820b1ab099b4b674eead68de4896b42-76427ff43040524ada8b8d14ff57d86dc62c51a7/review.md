# Proof Workflow review

Spring Boot #52270 · Keep the first property after a comment ending in a backslash

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U15.1 to U15.4 are the brief’s. Rows U15.5 to U15.7 were added by this run and registered with them, before any measurement. The observations are of PropertiesPropertySourceLoader on the two pinned core/spring-boot archives (4.0.10-SNAPSHOT) and Temurin 25.0.5+8, for ISO-8859-1 resources with no filename. Both builds resolved the Spring Framework 7.0.10 snapshot of 2026-10-16, as setup recorded. XML property files, list keys and a backslash anywhere but in a comment line are outside them. U15.7 covers 726 documents: either comment prefix, every comment body of up to four characters over a backslash, a hyphen and x, and three line terminators.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `01ab90a29820`.** The original JVM observation was `{"return": "bytes(20)=23 5C 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=null keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=false"}`.

**Landed revision `76427ff43040`.** The original JVM observation was `{"return": "bytes(20)=23 5C 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/01ab90a29820b1ab099b4b674eead68de4896b42...76427ff43040524ada8b8d14ff57d86dc62c51a7) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52270) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U15.1

One source with `(null, ok)` → one source with `(value, ok)` in lookup order.

Read the two properties following the comment.

JDK properties comments consume one physical line and both following assignments have complete keys and values.

Falsifier — The merged source loses `key`, changes `keep` or splits the document.

Alternative implementation — The merged source loses `key`, changes `keep` or splits the document.

Distinguishing public observation — Read the two properties following the comment. One source with `(null, ok)` → one source with `(value, ok)` in lookup order.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(20)=23 5C 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=null keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=false"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(20)=23 5C 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Variation · U15.2

One source with `(value, null)` → one with `(value, ok)`.

Reverse only the two assignment lines while keeping the lookup order fixed.

If the first following line is being consumed, the missing value follows its position.

Falsifier — The parent still loses `key` or the merge loses the now-adjacent `keep`.

Alternative implementation — The parent still loses `key` or the merge loses the now-adjacent `keep`.

Distinguishing public observation — Reverse only the two assignment lines while keeping the lookup order fixed. One source with `(value, null)` → one with `(value, ok)`.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(20)=23 5C 0A 6B 65 65 70 3D 6F 6B 0A 6B 65 79 3D 76 61 6C 75 65 / sources=1 / source[0](case): key=String(5)=value keep=null / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=false"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(20)=23 5C 0A 6B 65 65 70 3D 6F 6B 0A 6B 65 79 3D 76 61 6C 75 65 / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Control · U15.3

Both return one source with `(value, ok)`.

Remove only the comment's backslash.

A bare comment marker clearly terminates at LF.

Falsifier — Either loader drops a property even here.

Alternative implementation — Either loader drops a property even here.

Distinguishing public observation — Remove only the comment's backslash. Both return one source with `(value, ok)`.

Independent control — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(19)=23 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(19)=23 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Challenge · U15.4

One source with `(a, null)` → one with `(a, b)`.

Load `a=a`, `#---\` and `b=b` as three successive lines and read `a` then `b`.

A backslash after the three hyphens prevents a complete document separator. The JDK reader treats the entire middle line as a comment.

Falsifier — The merged loader produces two sources or consumes the final assignment.

Alternative implementation — The repair could end a plain comment at its line break and still read on past a marker of three hyphens with a backslash after it, or take that marker for a document separator.

Distinguishing public observation — Count the returned sources, read each key from each source in the fixed order, and compare with what java.util.Properties reads from the same bytes.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(13)=61 3D 61 0A 23 2D 2D 2D 5C 0A 62 3D 62 / sources=1 / source[0](case): a=String(1)=a b=null / jdk: a=String(1)=a b=String(1)=b / equalsJdk=false"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(13)=61 3D 61 0A 23 2D 2D 2D 5C 0A 62 3D 62 / sources=1 / source[0](case): a=String(1)=a b=String(1)=b / jdk: a=String(1)=a b=String(1)=b / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Challenge · U15.5

Parent: the load throws `IllegalStateException` with the message "Malformed \uxxxx encoding.", and the same loader then reads a file with a plain comment. Merge: one source with `(value, ok)`.

Load `#\users`, `key=value` and `keep=ok` as three lines: the comment begins with a backslash and the letter u.

A comment is not decoded. The JDK reads both properties from these bytes.

Falsifier — The merged load throws or loses a property, or the parent loads the file.

Alternative implementation — The repair could stop a comment from continuing onto the next line and still decode escapes inside it: a comment that begins like a Unicode escape would still stop the whole file from loading.

Distinguishing public observation — Load `#\users`, `key=value` and `keep=ok` as three lines: the comment begins with a backslash and the letter u. Parent: the load throws `IllegalStateException` with the message "Malformed \uxxxx encoding.", and the same loader then reads a file with a plain comment. Merge: one source with `(value, ok)`.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(25)=23 5C 75 73 65 72 73 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / load threw java.lang.IllegalStateException cause=null message=Malformed \\\\uxxxx encoding. / jdk: key=String(5)=value keep=String(2)=ok / afterwards, the same loader on a plain comment: probe=String(2)=ok"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(25)=23 5C 75 73 65 72 73 0A 6B 65 79 3D 76 61 6C 75 65 0A 6B 65 65 70 3D 6F 6B / sources=1 / source[0](case): key=String(5)=value keep=String(2)=ok / jdk: key=String(5)=value keep=String(2)=ok / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Challenge · U15.6

Parent: two sources, the first with `a` alone and the second with `b` alone. Merge: one source with `(a, b)`.

Load `a=a`, `#\---` and `b=b`: a backslash stands before the three hyphens.

A document separator is a comment prefix and exactly three hyphens. With a backslash between them the line is a comment, which is how the JDK reads it.

Falsifier — The merge splits the document, or the parent does not.

Alternative implementation — The brief’s separator row has its backslash after the hyphens, where the parent lost a property. Before them the parent read an escaped hyphen as a hyphen, so the same change can move where a document is split with no property going missing.

Distinguishing public observation — Load `a=a`, `#\---` and `b=b`: a backslash stands before the three hyphens. Parent: two sources, the first with `a` alone and the second with `b` alone. Merge: one source with `(a, b)`.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "bytes(13)=61 3D 61 0A 23 5C 2D 2D 2D 0A 62 3D 62 / sources=2 / source[0](case (document #0)): a=String(1)=a b=null / source[1](case (document #1)): a=null b=String(1)=b / jdk: a=String(1)=a b=String(1)=b / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(13)=61 3D 61 0A 23 5C 2D 2D 2D 0A 62 3D 62 / sources=1 / source[0](case): a=String(1)=a b=String(1)=b / jdk: a=String(1)=a b=String(1)=b / equalsJdk=true"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

### Challenge · U15.7

Parent: 90 lose `b`, the first being `#\` before LF, and 24 give two sources. Merge: none loses `b`, all 726 equal the JDK’s reading, and 6 give two sources, the exact markers `#---` and `!---`.

Load `a=a`, a comment line and `b=b` for either prefix (`#`, `!`), every comment body of zero to four characters over a backslash, a hyphen and `x`, and each of LF, CRLF and CR: 726 documents.

A transliteration of the pinned reader gives the counts. The JDK reads `a` and `b` from all 726.

Falsifier — A count differs, or a load throws.

Alternative implementation — The landed tests put the backslash last on a comment of one or four characters. The parent’s loss depends on where the backslash falls among the first characters, so a repair fitted to those shapes could leave others.

Distinguishing public observation — Load `a=a`, a comment line and `b=b` for either prefix (`#`, `!`), every comment body of zero to four characters over a backslash, a hyphen and `x`, and each of LF, CRLF and CR: 726 documents. Parent: 90 lose `b`, the first being `#\` before LF, and 24 give two sources. Merge: none loses `b`, all 726 equal the JDK’s reading, and 6 give two sources, the exact markers `#---` and `!---`.

Independent control — U15.3 — A bare comment marker clearly terminates at LF.

Independent control — U15.3

- **parent** · finite original JVM · matched. {"return": "documents=726 jdkReadsBoth=726 / sources: one=702 two=24 other=0 / equalsJdk=636 bLost=90 otherDifference=0 threw=0 / firstLost=String(2)=#\\\\ before String(1)=\\u000A"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)
- **fix** · finite original JVM · matched. {"return": "documents=726 jdkReadsBoth=726 / sources: one=720 two=6 other=0 / equalsJdk=726 bLost=0 otherDifference=0 threw=0 / firstLost=none"} [Evidence](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/observations.json)

## Preservation and coverage

Registered controls include U15.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 45.3 minutes after submission.

[`20261221-135850-boot-u11-u15-message-u15-2c2ddf08` job specification](../../../../../jobs/2026/12/21/20261221-135850-boot-u11-u15-message-u15-2c2ddf08.json)

[Execution record and original classpath](runs/20261221-135850-boot-u11-u15-message-u15-2c2ddf08/execution.json)

The public loader call beside the JDK’s own reading of the same bytes in examples/592-boot-properties-literal-keys/caller/PublicCaller.java (as of a2597cc1379d) is kept. A comment with the logical lines after it as one resource, and the count of sources, are new. No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U11 to U15 (EW-1 to EW-3 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
