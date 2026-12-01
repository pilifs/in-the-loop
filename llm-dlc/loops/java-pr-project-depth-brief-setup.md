# Setup of the Java project-depth brief

The setup phase of [`java-pr-project-depth-brief.md`](java-pr-project-depth-brief.md), done through the
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) skill. One request covers the whole batch:
[`verification/setups/java-pr-project-depth/request.json`](../../verification/setups/java-pr-project-depth/request.json),
written by `make_request.py` beside it, which copies every revision from the brief's case paragraphs by command
(both of the brief's forms: `Compare parent … with landed …` and `Landed comparison [P → F]`).

The brief names no existing setup request and no comparison record, and none of its 50 pull requests is a case of
an earlier setup request here, so there is no receipt to reuse: every case is set up afresh.

## What was asked

- **50 cases** over 8 repositories: Commons IO (6), Lucene (10), Avro (5), parquet-java (6), Jackson Databind (6),
  Jackson Core (5), Spring Framework (7), Log4j 2 (5). Each case is labelled `REPO-N` (a label of this setup, not
  an example id) and pins both sides the brief compares: the parent and the landed commit. The submitted head and
  target tip are not pinned: no claim compares them.
- **Where from.** 82 of the 100 revisions are not in this machine's mirrors (all of them shallow), so the pin job
  fetches them from each project's own GitHub repository. Dependencies are to resolve through the door: the S
  batch's full mirror on this machine first, then Maven Central and the Gradle plugin portal.
- **Two stages**, as in the fast-follow setup: the pin first, so that the build files the tasks depend on (each
  Gradle wrapper's version, each Maven build's modules and toolchain) can be read from the mirrors; then one
  `landed-tests` task a case at `tests-run`.

## What was decided

The judgment calls are numbered in the record below; in short:
- **One task a buildable case**, `landed-tests` at `tests-run`, run by
  [`case_task.sh`](../../verification/setups/java-pr-project-depth/case_task.sh), adapted from the fast-follow
  setup's (47 of 47 ready there): each pin fetched by its id from the mirror into a repository of the step's own;
  the landed test classes at the fix and the parent's own copies at the parent (an abstract one through its
  concrete subclasses: Lucene's `BaseKnnVectorQueryTestCase`); the jars of the changed modules with the hash of
  every class compiled from a changed file, and each Maven module's runtime class path. The fix's tests on the
  parent's code run in the consuming job and record a verdict.
- **Builds.** Maven 3.10.0 on JDK 21 for Commons IO, Jackson (2.x and 3.x), Avro (with toolchains 11, 17 and 21,
  which its root POM demands) and Log4j 2 (2.x line), with checks and reports skipped. Gradle at each pin's own
  wrapper version (9.6.1 to 9.9.2, pinned and laid in the view) on JDK 25 for Lucene (whose `minJava` is 25) and
  Spring; Lucene's `gradle.properties` is written by its own generator, as its `gradlew` does.
- **SNAPSHOT inputs.** Jackson's SNAPSHOT parents come from Sonatype's Central snapshots, which the POMs declare
  (not on the machine's list: warned, and already proposed for the user); Spring's from repo.spring.io.
- **parquet-java** cannot be built from what this machine may use: every module depends on
  `parquet-format-structures`, whose build runs a `thrift` 0.25.0 executable this machine does not hold, and the
  pins' 1.19.0-SNAPSHOT siblings are not published. Its six cases fall back to released inputs on both sides
  (1.19.0, 1.18.3, 1.18.2, 1.18.1 by git blob id of the changed files), with no task.

## Progress

- Stage 1: the pin job fetched the 100 revisions into the mirrors (job
  `20261201-100000-java-pr-project-dept-pin-af55a312`, passed) and the lock composed with no problems. Signatures:
  79 verified against the batch's keys, 9 missing, 11 not checked (a key not among the batch's), none failed,
  over 99 distinct revisions (parquet #3886's fix is #3950's parent).
- Stage 2: the request gained the 44 tasks, the JDKs, Maven, the seven Gradle distributions and the parquet
  fallback, and is pinned again (batch `java-pr-project-depth-pin`: the pin job and 12 released-input jobs). The
  pin job passed and the lock composed again with no problems (125 entries). Of the parquet sides, only the
  parents of #3867, #3870 and #3915 match a release (1.18.1 and 1.18.2); no landed side matches one, and the
  sources of 1.19.0 and 1.18.3 are not on Maven Central (J11).
- Stage 3: the 44 `landed-tests` tasks submitted as batch `java-pr-project-depth`.
