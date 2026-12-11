# Setup of pr-commons-text-768-6142adec02c9

Setup agent (Claude Opus 5.5) for `verification/projects/apache/commons-text/768/a6cbba814422a06a0366468b2346f52aaacf8f3d-81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81/pr-commons-text-768-6142adec02c9-brief.md`, through `/run-setup`.

## What was asked

One request, `verification/setups/pr-commons-text-768-6142adec02c9/request.json`, case `pr-768`: the Proof Workflow's immutable pair (parent `a6cbba814422`, fix `81de4f7a7c7d`) from this machine's bare mirror of apache/commons-text, resolved through a Maven door from the S-batch mirror on this machine first, then Maven Central. Three tasks, following the precedent of the #770 setup on the same repository, Maven and JDK:

- `landed-tests` at `tests-run`: the task template, runtime closure kept. The landing adds `StringMatcherTest`, which the parent lacks, so the parent side is build-only (the template's rule).
- `caller-runtime` at `builds`: the plan's route, observation and checker task, the template's step on the same spec (routing subject `subject-35d5acf78d59`, claims 768.1-768.4 and the formal attempt).
- `attached-test-jar` at `builds`: the plan's compile task (routing subject `subject-a01f163e392e`, claims 768.5-768.6), with the step `attached_test_jar.py` beside the request, adapted unchanged but for the case from the #770 setup: each pin's original main JAR and `-tests.jar` with member inventories, and the ordered test class path a consumer loads `StringMatcherTest` with.

## What was decided

See the judgment calls in the setup record below.
