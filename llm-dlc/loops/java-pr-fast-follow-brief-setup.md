# Setup of the Java fast-follow brief

The setup phase of [`java-pr-fast-follow-brief.md`](java-pr-fast-follow-brief.md), done through the
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) skill. One request covers the whole batch:
[`verification/setups/java-pr-fast-follow/request.json`](../../verification/setups/java-pr-fast-follow/request.json),
written by `make_request.py` beside it, which copies every revision from the brief's headings by command.

## What was asked

- **50 cases** over 14 repositories (Commons IO, Codec, Collections and Lang; Gson; Spring Framework; jsoup;
  Jackson Core and Databind; Vavr; AssertJ; Caffeine; Logback; JUnit). Each case is labelled `REPO-N` (a label of
  this setup, not an example id) and pins both sides the brief compares: the first parent and the landed commit.
  The submitted head and target tip are not pinned (J1).
- **Where from.** Only 7 of the 100 revisions were in this machine's mirrors, so the pin job fetches the rest
  from each project's own GitHub repository (J2). Dependencies resolve through the door: the S batch's full mirror
  on this machine first, then Maven Central and the Gradle plugin portal.
- **Toolchain.** The Temurin JDKs 8, 11, 17, 21 and 25 and Maven 3.10.0 this machine holds; each Gradle
  distribution a revision's wrapper names is added in the second stage.
- **Two stages** (J3): the pin first, so that the build files the tasks depend on can be read from the mirrors;
  then one `landed-tests` task a case at `tests-run`: the landed test classes at the fix and the parent's own
  copies at the parent, with the jars of each pin.

## Progress

- Stage 1: the pin job of batch `java-pr-fast-follow-pin` is submitted.
