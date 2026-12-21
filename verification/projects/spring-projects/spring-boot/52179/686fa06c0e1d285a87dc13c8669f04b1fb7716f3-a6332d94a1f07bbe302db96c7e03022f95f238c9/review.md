# Proof Workflow review

Spring Boot #52179 · Preserve integer values across separator whitespace

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U06.1 to U06.4 are the brief’s. Row U06.5 was added by this run and registered with them, before any measurement. The observations are of the explicitly constructed BasicJsonParser on the two pinned core/spring-boot archives and Temurin 25.0.5+8. They say nothing of the Jackson or Gson parsers on the same class path, of other whitespace than one space before a comma, or of integers outside those asked. Both builds resolved the Spring Framework 7.0.10 snapshot of 2026-10-16 (spring-core 7.0.10-20261016.104357-125), as setup recorded; the parser reads no class of it but StringUtils and Assert.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `686fa06c0e1d`.** The original JVM observation was `{"return": "size=2 / [0]=java.lang.Double(1.0) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=false"}`.

**Landed revision `a6332d94a1f0`.** The original JVM observation was `{"return": "size=2 / [0]=java.lang.Long(1) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/686fa06c0e1d285a87dc13c8669f04b1fb7716f3...a6332d94a1f07bbe302db96c7e03022f95f238c9) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52179) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U06.1

`[Double(1.0), Long(2)]` → `[Long(1), Long(2)]`.

Parse `[1 ,2]`.

The extra space belongs to the separator. The same parser on `[1,2]` supplies the representation for the two integral tokens.

Falsifier — The first merged number still has a different class from the compact form.

Alternative implementation — The first merged number still has a different class from the compact form.

Distinguishing public observation — Parse `[1 ,2]`. `[Double(1.0), Long(2)]` → `[Long(1), Long(2)]`.

Independent control — U06.3 — Each decimal integer is representable exactly by `Long.valueOf`.

Independent control — U06.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Double(1.0) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Long(1) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)

### Variation · U06.2

`[Double(2.0), Long(1)]` → `[Long(2), Long(1)]`.

Reverse the numbers alone, keeping the space in its original slot in `[2 ,1]`.

The array retains its order and the only disputed whitespace now follows 2.

Falsifier — The wrong type tracks the value 1 across positions, or the merge swaps the numbers back.

Alternative implementation — The wrong type tracks the value 1 across positions, or the merge swaps the numbers back.

Distinguishing public observation — Reverse the numbers alone, keeping the space in its original slot in `[2 ,1]`. `[Double(2.0), Long(1)]` → `[Long(2), Long(1)]`.

Independent control — U06.3 — Each decimal integer is representable exactly by `Long.valueOf`.

Independent control — U06.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Double(2.0) longValue=2 / [1]=java.lang.Long(1) longValue=1 / jdkLongs=[2, 1] valuesMatch=true classesMatchCompact=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Long(2) longValue=2 / [1]=java.lang.Long(1) longValue=1 / jdkLongs=[2, 1] valuesMatch=true classesMatchCompact=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)

### Control · U06.3

Both yield `Long(1)` followed by `Long(2)`.

Parse compact `[1,2]`.

Each decimal integer is representable exactly by `Long.valueOf`.

Falsifier — Either compact result contains a floating-point number.

Alternative implementation — Either compact result contains a floating-point number.

Distinguishing public observation — Parse compact `[1,2]`. Both yield `Long(1)` followed by `Long(2)`.

Independent control — Each decimal integer is representable exactly by `Long.valueOf`.

Independent control — U06.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Long(1) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Long(1) longValue=1 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[1, 2] valuesMatch=true classesMatchCompact=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)

### Challenge · U06.4

`Double` giving `9007199254740992` → `Long` giving `9007199254740993`. The second element stays `Long(2)`.

Parse `[9007199254740993 ,2]` and read the first `longValue()` alongside its class.

The first number is one above 2 to the power 53. It fits in a long but rounds down in the nearest-even binary64 conversion.

Falsifier — The merge agrees on small integers yet loses the low bit of this one.

Alternative implementation — A repair could make small integers look right, or a check could read only longValue(): 1 and 2 then pass while an integer above 2^53 still loses its low bit.

Distinguishing public observation — Read each element in order: its runtime class, its printed value and its longValue(), beside the JDK’s own Long.parseLong of every token, and compare the classes with those of the compact spelling of the same list.

Independent control — U06.3 — Each decimal integer is representable exactly by `Long.valueOf`.

Independent control — U06.3

- **parent** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Double(9.007199254740992E15) longValue=9007199254740992 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[9007199254740993, 2] valuesMatch=false classesMatchCompact=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)
- **fix** · finite original JVM · matched. {"return": "size=2 / [0]=java.lang.Long(9007199254740993) longValue=9007199254740993 / [1]=java.lang.Long(2) longValue=2 / jdkLongs=[9007199254740993, 2] valuesMatch=true classesMatchCompact=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)

### Challenge · U06.5

Parent: 2,048 Doubles, of which 512 differ from N (each odd N above 2^53), the lowest 9007199254740993. Landing: 2,048 Longs, every one equal to N. The second element is Long(2) each time on both.

Parse `[N ,2]` for every integer N from 2^53 − 1024 to 2^53 + 1023, with a new parser each time, and count the class and the exactness of the first element.

Up to 2^53 every integer is a binary64 value. Above it only the even ones are, so 512 of the 1,023 integers past the edge cannot survive a Double.

Falsifier — A count differs on either revision, or the landing leaves a Double anywhere in the window.

Alternative implementation — The value 9007199254740993 could be a special case: a parser that misreads one literal, or only values elsewhere, would pass U06.4 and fail this count.

Distinguishing public observation — Parse `[N ,2]` for every integer N from 2^53 − 1024 to 2^53 + 1023, with a new parser each time, and count the class and the exactness of the first element. Parent: 2,048 Doubles, of which 512 differ from N (each odd N above 2^53), the lowest 9007199254740993. Landing: 2,048 Longs, every one equal to N. The second element is Long(2) each time on both.

Independent control — U06.3 — Each decimal integer is representable exactly by `Long.valueOf`.

Independent control — U06.3

- **parent** · finite original JVM · matched. {"return": "window=[9007199254739968..9007199254742015] count=2048 / firstLong=0 firstDouble=2048 / exact=1536 inexact=512 lowestInexact=9007199254740993 / secondIsLong2=2048"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)
- **fix** · finite original JVM · matched. {"return": "window=[9007199254739968..9007199254742015] count=2048 / firstLong=2048 firstDouble=0 / exact=2048 inexact=0 lowestInexact=none / secondIsLong2=2048"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/observations.json)

## Preservation and coverage

Registered controls include U06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.1 minutes after submission.

[`20261221-120827-boot-u06-u10-json-co-u06-a631aea7` job specification](../../../../../jobs/2026/12/21/20261221-120827-boot-u06-u10-json-co-u06-a631aea7.json)

[Execution record and original classpath](runs/20261221-120827-boot-u06-u10-json-co-u06-a631aea7/execution.json)

No earlier fixture or verdict is reused: the brief found no parser fixture for this question. Recorder.java is new in this registration and byte-identical in U06, U07, U08 and U09 (EW-1 and EW-2 of the brief); each pair compiles its own copy. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
