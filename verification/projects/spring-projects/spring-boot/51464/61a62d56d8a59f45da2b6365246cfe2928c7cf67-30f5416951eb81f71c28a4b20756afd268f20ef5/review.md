# Proof Workflow review

Spring Boot #51464 · Keeping a supplementary character across JSON appends

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U09.1 to U09.4 are the brief’s. Rows U09.5 to U09.7 were added by this run and registered with them, before any measurement. The observations are of WritableJson.toByteArray on the two pinned core/spring-boot archives and Temurin 25.0.5+8, in UTF-8, on one thread. Other charsets, appends that cross a buffer expansion and concurrent use are outside them. U09.7 covers every supplementary code point in one pattern of four appends, and no other pattern. Both builds resolved released Spring Framework 7.0.9 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `61a62d56d8a5`.** The original JVM observation was `{"return": "bytes(3)=22 3F 22 / decoded=U+0022 U+003F U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=false"}`.

**Landed revision `30f5416951eb`.** The original JVM observation was `{"return": "bytes(6)=22 F0 9F 98 80 22 / decoded=U+0022 U+1F600 U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/61a62d56d8a59f45da2b6365246cfe2928c7cf67...30f5416951eb81f71c28a4b20756afd268f20ef5) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51464) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U09.1

The quoted payload decodes as `?` → the single code point U+1F600, with both quotes intact.

Append the high surrogate followed by the low surrogate.

The ordered pair denotes one supplementary character. `String.getBytes(UTF_8)` provides the whole-string oracle.

Falsifier — The merge inserts a replacement, drops either quote or emits two characters.

Alternative implementation — The merge inserts a replacement, drops either quote or emits two characters.

Distinguishing public observation — Append the high surrogate followed by the low surrogate. The quoted payload decodes as `?` → the single code point U+1F600, with both quotes intact.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "bytes(3)=22 3F 22 / decoded=U+0022 U+003F U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(6)=22 F0 9F 98 80 22 / decoded=U+0022 U+1F600 U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Variation · U09.2

One quoted `?` → two quoted question marks within a single string, `"??"`.

Reverse only the two surrogate appends, keeping the quotes.

Low then high makes two malformed units. The UTF-8 replacement policy yields one question mark per unit. The parent drops the trailing high unit before the quote.

Falsifier — The merge silently drops one unit or accepts the reversed pair as U+1F600.

Alternative implementation — The merge silently drops one unit or accepts the reversed pair as U+1F600.

Distinguishing public observation — Reverse only the two surrogate appends, keeping the quotes. One quoted `?` → two quoted question marks within a single string, `"??"`.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "bytes(3)=22 3F 22 / decoded=U+0022 U+003F U+0022 / jdk(4)=22 3F 3F 22 / equalsJdk=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(4)=22 3F 3F 22 / decoded=U+0022 U+003F U+003F U+0022 / jdk(4)=22 3F 3F 22 / equalsJdk=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Control · U09.3

Both arrays equal the JDK encoding of the quoted character.

Send the valid pair as a single `String` between the quotes.

With the complete pair available at once, no state needs to survive an append boundary.

Falsifier — A version changes the code point even with contiguous input.

Alternative implementation — A version changes the code point even with contiguous input.

Distinguishing public observation — Send the valid pair as a single `String` between the quotes. Both arrays equal the JDK encoding of the quoted character.

Independent control — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "bytes(6)=22 F0 9F 98 80 22 / decoded=U+0022 U+1F600 U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(6)=22 F0 9F 98 80 22 / decoded=U+0022 U+1F600 U+0022 / jdk(6)=22 F0 9F 98 80 22 / equalsJdk=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Challenge · U09.4

Only the array loses the character on the parent → all three outputs agree and retain U+1F600.

Let `JsonWriter.standard()` write a one-entry map with key `msg` and the valid character as value. Compare `toByteArray()` with `toJsonString().getBytes(UTF_8)` and the bytes from `toOutputStream` into a fresh `ByteArrayOutputStream`.

The text path and stream writer independently preserve the same string property. This exercises the shipped writer’s own chunking.

Falsifier — The split lambda works on the merge but the map’s array still differs from the text or stream.

Alternative implementation — The repair could hold a surrogate only for the single-character appends of the lambda, while the shipped writer’s own appends of names, quotes and values reach the encoder another way.

Distinguishing public observation — Compare the complete bytes, in hex, with the JDK’s one-pass UTF-8 encoding of the same UTF-16 units, and decode them to code points. For the shipped writer compare the array with the text and the stream of the same WritableJson.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "array(11)=7B 22 6D 73 67 22 3A 22 3F 22 7D / text(14)=7B 22 6D 73 67 22 3A 22 F0 9F 98 80 22 7D / stream(14)=7B 22 6D 73 67 22 3A 22 F0 9F 98 80 22 7D / arrayEqualsText=false streamEqualsText=true arrayHasFace=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "array(14)=7B 22 6D 73 67 22 3A 22 F0 9F 98 80 22 7D / text(14)=7B 22 6D 73 67 22 3A 22 F0 9F 98 80 22 7D / stream(14)=7B 22 6D 73 67 22 3A 22 F0 9F 98 80 22 7D / arrayEqualsText=true streamEqualsText=true arrayHasFace=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Challenge · U09.5

Parent: one byte, the quote. Landing: the quote and one question mark, which the JDK gives for the same two units.

Append a quote and then the high surrogate alone, with nothing after it, and take the bytes.

A unit held back for a possible partner has to be written when the input ends. An unpaired high surrogate is malformed input, and the replacement policy gives one question mark.

Falsifier — The landing drops the held unit, or writes it twice.

Alternative implementation — A buffer that waits for the low surrogate could wait for ever: the last unit of the input would then vanish on the landing as on the parent.

Distinguishing public observation — Append a quote and then the high surrogate alone, with nothing after it, and take the bytes. Parent: one byte, the quote. Landing: the quote and one question mark, which the JDK gives for the same two units.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "bytes(1)=22 / decoded=U+0022 / jdk(2)=22 3F / equalsJdk=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bytes(2)=22 3F / decoded=U+0022 U+003F / jdk(2)=22 3F / equalsJdk=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Variation · U09.6

Parent: `22`, then `3F 22`. Landing: `22 3F`, then `3F 22`. On neither does the second array hold U+1F600.

On one thread take the bytes of two writables in turn: a quote then the high surrogate, and then the low surrogate then a quote.

The module keeps one encoder for each thread. Each call is an input of its own: a unit pending at the end of one must not pair with the first unit of the next.

Falsifier — The landing’s second array holds F0 9F 98 80, or its first lacks the question mark.

Alternative implementation — The held surrogate lives in an object the next call on the thread reuses: it could survive the reset and join the next call’s first unit.

Distinguishing public observation — On one thread take the bytes of two writables in turn: a quote then the high surrogate, and then the low surrogate then a quote. Parent: `22`, then `3F 22`. Landing: `22 3F`, then `3F 22`. On neither does the second array hold U+1F600.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "first(1)=22 equalsJdk=false / second(2)=3F 22 equalsJdk=true / carried=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "first(2)=22 3F equalsJdk=true / second(2)=3F 22 equalsJdk=true / carried=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

### Challenge · U09.7

Parent: none of the 1,048,576 arrays equals the JDK’s, and every one is `22 3F 22`. Landing: all 1,048,576 are equal.

For every supplementary code point, U+10000 to U+10FFFF, append a quote, its high surrogate, its low surrogate and a quote in four calls, and compare the bytes with the JDK’s.

Every supplementary code point is one high and one low surrogate, and the encoder treats a pair alike whatever its value.

Falsifier — A count differs: a code point the landing still loses, or one the parent keeps.

Alternative implementation — U+1F600 is one pair of 1,048,576. A repair wrong at the edges of the surrogate ranges would pass the single example.

Distinguishing public observation — For every supplementary code point, U+10000 to U+10FFFF, append a quote, its high surrogate, its low surrogate and a quote in four calls, and compare the bytes with the JDK’s. Parent: none of the 1,048,576 arrays equals the JDK’s, and every one is `22 3F 22`. Landing: all 1,048,576 are equal.

Independent control — U09.3 — With the complete pair available at once, no state needs to survive an append boundary.

Independent control — U09.3

- **parent** · finite original JVM · matched. {"return": "codePoints=1048576 equalsJdk=0 questionMark=1048576 firstDifferent=U+10000"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)
- **fix** · finite original JVM · matched. {"return": "codePoints=1048576 equalsJdk=1048576 questionMark=0 firstDifferent=none"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/observations.json)

## Preservation and coverage

Registered controls include U09.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.2 minutes after submission.

[`20261221-120827-boot-u06-u10-json-co-u09-f4df20fc` job specification](../../../../../jobs/2026/12/21/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc.json)

[Execution record and original classpath](runs/20261221-120827-boot-u06-u10-json-co-u09-f4df20fc/execution.json)

The byte-array comparison of examples/625-boot-json-successive-events/caller/PublicCaller.java (as of 34da303ab808) is kept, with its successive encodes on one thread (U09.6). The controlled split between two UTF-16 units is new (EW-2). No observation or verdict of that example is reused. Recorder.java is new in this registration and byte-identical in U06, U07, U08 and U09 (EW-1 and EW-2 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
