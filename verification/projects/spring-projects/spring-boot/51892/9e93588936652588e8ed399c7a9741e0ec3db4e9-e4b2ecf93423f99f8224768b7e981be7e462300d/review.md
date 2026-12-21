# Proof Workflow review

Spring Boot #51892 · Formatting a zero period in weeks

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U10.1 to U10.4 are the brief’s. Rows U10.5 to U10.6 were added by this run and registered with them, before any measurement. The observations are of PeriodStyle.SIMPLE and ApplicationConversionService on the two pinned core/spring-boot archives, released Spring Framework 7.0.9 and Temurin 25.0.5+8. Parsing with a unit, the ISO style and binding through an application context are outside them. U10.6 covers Period.ZERO under every ChronoUnit and under none; nonzero periods are asked in U10.2 and U10.5 alone.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `9e9358893665`.** The original JVM observation was `{"return": "print threw java.lang.IllegalStateException message=intValue cannot be extracted from WEEKS cause=null / afterwards print(ZERO, DAYS)=0d"}`.

**Landed revision `e4b2ecf93423`.** The original JVM observation was `{"return": "print=0w / parse=P0D equalsInput=true isZero=true"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/9e93588936652588e8ed399c7a9741e0ec3db4e9...e4b2ecf93423f99f8224768b7e981be7e462300d) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51892) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U10.1

`IllegalStateException` mentioning `WEEKS` → `"0w"`, which parses as `Period.ZERO`.

Print zero with `WEEKS`, then parse the result.

Zero weeks spans zero days. The simple grammar accepts `w` and the selected unit determines the zero suffix.

Falsifier — The merge prints `"0d"`, rejects zero or cannot read its own text.

Alternative implementation — The merge prints `"0d"`, rejects zero or cannot read its own text.

Distinguishing public observation — Print zero with `WEEKS`, then parse the result. `IllegalStateException` mentioning `WEEKS` → `"0w"`, which parses as `Period.ZERO`.

Independent control — U10.3 — Zero with an established year suffix is covered by the existing converter examples.

Independent control — U10.3

- **parent** · finite original JVM · matched. {"return": "print threw java.lang.IllegalStateException message=intValue cannot be extracted from WEEKS cause=null / afterwards print(ZERO, DAYS)=0d"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "print=0w / parse=P0D equalsInput=true isZero=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

### Variation · U10.2

Both print `"7d"` and read back `Period.ofDays(7)`.

Change only the value to `Period.ofWeeks(1)`.

A nonzero `Period` stores a week as seven days. Simple output uses the stored components.

Falsifier — Either version gives `"1w"` or rounds down to zero.

Alternative implementation — Either version gives `"1w"` or rounds down to zero.

Distinguishing public observation — Change only the value to `Period.ofWeeks(1)`. Both print `"7d"` and read back `Period.ofDays(7)`.

Independent control — U10.3 — Zero with an established year suffix is covered by the existing converter examples.

Independent control — U10.3

- **parent** · finite original JVM · matched. {"return": "print=7d / parse=P7D equalsInput=true isZero=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "print=7d / parse=P7D equalsInput=true isZero=false"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

### Control · U10.3

Both print `"0y"` and parse back to zero.

Print `Period.ZERO` using `ChronoUnit.YEARS`.

Zero with an established year suffix is covered by the existing converter examples.

Falsifier — The merge always chooses weeks for zero.

Alternative implementation — The merge always chooses weeks for zero.

Distinguishing public observation — Print `Period.ZERO` using `ChronoUnit.YEARS`. Both print `"0y"` and parse back to zero.

Independent control — Zero with an established year suffix is covered by the existing converter examples.

Independent control — U10.3

- **parent** · finite original JVM · matched. {"return": "print=0y / parse=P0D equalsInput=true isZero=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "print=0y / parse=P0D equalsInput=true isZero=true"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

### Challenge · U10.4

Conversion fails with an `IllegalStateException` in the cause chain → a `String` equal to `"0w"`.

Convert zero with `new ApplicationConversionService().convert` using a `TypeDescriptor` for a `Period` field bearing `@PeriodFormat(PeriodStyle.SIMPLE)` and `@PeriodUnit(ChronoUnit.WEEKS)`, targeting `TypeDescriptor.valueOf(String.class)`.

The field supplies the same style and unit as the direct call. A fallback ISO conversion would render `"P0D"`.

Falsifier — Direct printing succeeds on the merge but field conversion fails or returns ISO text.

Alternative implementation — The direct call could be repaired while the converter loses the unit on the way, so that zero is printed in days, or falls back to the ISO style: the text would be 0d or P0D.

Distinguishing public observation — Record the literal printed text, or the thrown type with its message, and read the text back with the same style. Repeat through the conversion service with the descriptor of a real annotated field.

Independent control — U10.5 — A nonzero period is printed from its stored components, which the change leaves alone. The descriptor, the converter and the style are in use on both revisions.

Independent control — U10.5

- **parent** · finite original JVM · matched. {"throws": "org.springframework.core.convert.ConversionFailedException", "causes": ["org.springframework.core.convert.ConversionFailedException", "java.lang.IllegalStateException"]} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "annotated=true / class=java.lang.String value=0w iso=P0D"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

### Control · U10.5

Both return the String `3d`, and not the ISO text `P3D`.

Convert `Period.ofDays(3)` through the same service and the same annotated field’s descriptor.

A nonzero period is printed from its stored components, which the change leaves alone. The descriptor, the converter and the style are in use on both revisions.

Falsifier — Either revision fails or returns ISO text: the descriptor would then not carry the annotations, and U10.4 would say nothing about the change.

Alternative implementation — Either revision fails or returns ISO text: the descriptor would then not carry the annotations, and U10.4 would say nothing about the change.

Distinguishing public observation — Convert `Period.ofDays(3)` through the same service and the same annotated field’s descriptor. Both return the String `3d`, and not the ISO text `P3D`.

Independent control — A nonzero period is printed from its stored components, which the change leaves alone. The descriptor, the converter and the style are in use on both revisions.

Independent control — U10.5

- **parent** · finite original JVM · matched. {"return": "annotated=true / class=java.lang.String value=3d iso=P3D"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "annotated=true / class=java.lang.String value=3d iso=P3D"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

### Challenge · U10.6

Parent: `0d` for no unit and for DAYS, `0m` for MONTHS, `0y` for YEARS, IllegalStateException for WEEKS and IllegalArgumentException for the other twelve. Landing: the same, but WEEKS prints `0w`. Every printed text reads back as zero.

Print `Period.ZERO` under no unit and under each of the 16 `ChronoUnit` constants in their declared order, and read every printed text back.

The style knows four units. The change makes zero printable in the one that had no accessor, and leaves the units it does not know refused.

Falsifier — The landing changes the answer for any unit but WEEKS, or a printed zero does not read back as zero.

Alternative implementation — A repair that prints zero without asking the unit for a value could start to accept units the style does not know, or print every zero in weeks.

Distinguishing public observation — Print `Period.ZERO` under no unit and under each of the 16 `ChronoUnit` constants in their declared order, and read every printed text back. Parent: `0d` for no unit and for DAYS, `0m` for MONTHS, `0y` for YEARS, IllegalStateException for WEEKS and IllegalArgumentException for the other twelve. Landing: the same, but WEEKS prints `0w`. Every printed text reads back as zero.

Independent control — U10.3 — Zero with an established year suffix is covered by the existing converter examples.

Independent control — U10.3

- **parent** · finite original JVM · matched. {"return": "null=0d~P0D NANOS=IllegalArgumentException MICROS=IllegalArgumentException MILLIS=IllegalArgumentException SECONDS=IllegalArgumentException MINUTES=IllegalArgumentException HOURS=IllegalArgumentException HALF_DAYS=IllegalArgumentException DAYS=0d~P0D WEEKS=IllegalStateException MONTHS=0m~P0D YEARS=0y~P0D DECADES=IllegalArgumentException CENTURIES=IllegalArgumentException MILLENNIA=IllegalArgumentException ERAS=IllegalArgumentException FOREVER=IllegalArgumentException / printed=4 failed=13"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)
- **fix** · finite original JVM · matched. {"return": "null=0d~P0D NANOS=IllegalArgumentException MICROS=IllegalArgumentException MILLIS=IllegalArgumentException SECONDS=IllegalArgumentException MINUTES=IllegalArgumentException HOURS=IllegalArgumentException HALF_DAYS=IllegalArgumentException DAYS=0d~P0D WEEKS=0w~P0D MONTHS=0m~P0D YEARS=0y~P0D DECADES=IllegalArgumentException CENTURIES=IllegalArgumentException MILLENNIA=IllegalArgumentException ERAS=IllegalArgumentException FOREVER=IllegalArgumentException / printed=5 failed=12"} [Evidence](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/observations.json)

## Preservation and coverage

Registered controls include U10.3, U10.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 20.0 minutes after submission.

[`20261221-120827-boot-u06-u10-json-co-u10-199908fd` job specification](../../../../../jobs/2026/12/21/20261221-120827-boot-u06-u10-json-co-u10-199908fd.json)

[Execution record and original classpath](runs/20261221-120827-boot-u06-u10-json-co-u10-199908fd/execution.json)

The annotated-member and conversion boundary of examples/589-boot-constructor-default-duration/caller/PublicCaller.java (as of a2597cc1379d) is kept, with a Period field, an explicit unit and the conversion service called directly in place of a bound Duration. No observation or verdict of that example is reused. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
