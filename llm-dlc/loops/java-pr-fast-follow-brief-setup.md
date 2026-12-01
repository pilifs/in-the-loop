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

## What was decided

The judgment calls are numbered in the record below; in short:
- **One task a case**, `landed-tests` at `tests-run`, run by
  [`case_task.sh`](../../verification/setups/java-pr-fast-follow/case_task.sh): a shared clone of the mirror at
  each pin, the landed test classes at the fix and the parent's own copies at the parent (an abstract one through
  its concrete subclasses), the jars of the changed modules with the hash of every class compiled from a changed
  file, and for Maven builds each module's runtime class path. The fix's tests on the parent's code run in the
  consuming job and record a verdict.
- **Builds.** Maven 3.10.0 on JDK 21 (JDK 25 for AssertJ), with checks and reports skipped. Gradle at each pin's
  own wrapper version (9.7.0-rc-1 to 9.9.2, pinned and laid in the view) on JDK 25 with toolchains 17 to 25.
- **SNAPSHOT inputs.** Jackson's SNAPSHOT parents and Databind's jackson-core come from Sonatype's Central
  snapshots, which the poms declare (warned and proposed: not on the machine's list); Spring's from
  repo.spring.io. Both serve the snapshot current when resolved, not necessarily the one at the commit.
- **Caffeine** asks for a JDK 26, which this machine does not hold. Its JCache case (#2028) falls back to released
  inputs on both sides; the two simulator cases (#1982, #1990) get no task, since no release publishes the
  simulator. A JDK 26 placed on the machine would let them be set up from source.

## Progress

- Stage 1: the pin job fetched the 100 revisions into the mirrors (job `20261201-043000-java-pr-fast-follow-pin-899bd9fc`, passed).
  The gson and jackson-databind mirrors are shallow from an earlier fetch; both commits of each pair are held.
- Stage 2: the request gained the tasks, the six Gradle distributions, JDK 24 and the Caffeine fallback, and is
  pinned again (batch `java-pr-fast-follow-pin`: the pin job and two released-input jobs).
