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

(Filled in as the stages go; the numbered judgment calls are in the record below.)

## Progress

- Stage 1: the request pins the 100 revisions (batch `java-pr-project-depth-pin`, one pin job).
