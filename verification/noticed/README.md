# Noticed without a case

Things that another project might want to hear and that no case has the JARs of, one folder for each project.
Use that project's pull request or issue link. Rerun the check if you change the JDK or the order or versions of the JARs.
[How to add one](../../llm-dlc/finding-confirmation.md#what-you-noticed-beside-the-claims) ·
What is ready and what is missing: `python3 factory upstream`

## What became of the older register

[VF-065](../findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) collected such things
by hand until December 2026. On 2026-12-24 each entry without a judged result was compared with the project's newest source
and its tracker.

**In the list now:** Avro (2 and 26), ical4j (3), JGraphT (6), Commons Compress (8), Spring Framework (13, 14, 17 and 20), and from
the table the Spring Boot rows U49, V04.8 and V05. Each has a program or steps that show it.

**Nothing left to report:**

| Entry | Why |
|---|---|
| 1 Lucene #15727 | repaired by [#17096](https://github.com/apache/lucene/pull/17096) |
| 9 Agrona #202 | repaired by [#417](https://github.com/aeron-io/agrona/pull/417) |
| 10 libGDX #7278 | repaired by [#7522](https://github.com/libgdx/libgdx/pull/7522) |
| 12 Spring Framework #30530, 19 #22392 | the strict setter was taken out in 2023, and the lost method concerns 5.1.5 of 2019 |
| 22 Spring Framework #34709 | known: [#37419](https://github.com/spring-projects/spring-framework/pull/37419) is open |
| 25 and 29 Commons IO #860 | the shorter window after a later mark is repaired, and the Javadoc now says that a skip may pass a mark |
| 27 Resilience4j #2067 | known: [#2551](https://github.com/resilience4j/resilience4j/issues/2551) is open |
| 4 jOOλ #418 | only offsets near `Long.MAX_VALUE` overflow, and a comment at that line already asks about it |
| 5 picocli #1529 | takes an alias that equals the command's own name and is removed while the program runs |
| 7 Commons Statistics #140 | only probabilities below the smallest normal double |
| 11 Spring Framework #37193 | a retry value may end with a blank. Everything else that is no number is ignored by now |
| 15 Spring Framework #36207 | an empty list stays an empty text, as before. Only subclasses can ask for another marker |
| 16 Spring Framework #36626 | takes a subclass whose getter answers something else than its field |
| 18 Spring Framework #30020 | the message names three ways out, and two of them work |
| 21 Spring Framework #37332 | the map promises only to be partly changeable |
| 23 Spring Framework #35140 | takes a jitter of more than 292 years |
| 24 Spring Framework #37465 | takes a direct call of a callback that only the framework calls |
| 28 AssertJ #3710 | takes a record whose getter and component of one name disagree |
| V08.8 Spring Boot #52819 | the address it refuses is no legal URI |
| Setup of T5, Maven Surefire 3.6.0 | repaired in 3.6.1, whose filter no longer cuts `.java` out of a package name such as `com.github.javaparser` |
| Setup of A4 and I7, `org.apache:apache-resource-bundles:2` | its checksums on Maven Central are those of an empty file. Published files stay as they are, and a project with a newer Apache parent (40) doesn't need this one |
| Setup of C2, Eclipse Collections #1786 | takes a build of that project itself in a folder whose path contains `test` or `impl` |

Entries 31 and 32 are judged in their cases, like 30 and all from 33 on.

**Older Spring Boot examples** with a prediction that failed or stayed open hold nothing to report either. In 613 and 620 the
prediction was wrong: Boot hands out Spring's wrapped cache value, and it offers no component below an additional health
path. 595 takes a comma in the name of a message bundle. 631 is named in [its own pull
request](https://github.com/spring-projects/spring-boot/pull/52244), and the newest loader reads a package's manifest once it
has found the class. 642 and 646 left contrived input unmeasured.
