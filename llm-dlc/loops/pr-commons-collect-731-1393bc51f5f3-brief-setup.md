# Setup: pr-commons-collect-731-1393bc51f5f3-brief

Setup phase for [the brief](pr-commons-collect-731-1393bc51f5f3-brief.md) (Commons Collections #731: what
`putAll(key, values)` stores in a transforming multimap, and whether the attached test JAR carries the new Jupiter
tests), done with `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-commons-collect-731-1393bc51f5f3/request.json`,
case `pr-731`, with its immutable pair (parent `b76ec29cbf3b5659de244fe643b4875726a8fa49`, fix
`b0ce37f0d62f0a6efa306d90d446f6d0f9549bdb`) and an empty task list. I kept that request and completed it (J1–J4):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/commons-collections.git`, which already
  holds both pins. The request had named an `apache/` path that does not exist;
- `routingIndex` names `llm-dlc/loops/pr-commons-collect-731-1393bc51f5f3-brief.routing.json` by its SHA-256
  (decision `build-proof`, two subjects);
- three tasks, all on Maven 3.10.0 and Temurin JDK 21.0.13 (the plan's JDK feature 21):
  - `landed-tests` at `tests-run`: the task template, with the runtime closure kept. It runs the landed
    `TransformedMultiValuedMapTest` on the fix, and the parent's own copy of that class on the parent;
  - `caller-runtime` at `builds`: the same template step under the plan's observation task name (subject
    `subject-723e8c871630`). It gives each pin's original main JAR and its ordered runtime scope for Q1–Q5;
  - `attached-test-jar` at `builds`: the plan's compile task (subject `subject-76beb519ebb5`, focused /
    artifact-check), with its own step `attached_test_jar.py` beside the request. The template does not keep a
    `-tests.jar`. At each pin, with that pin's own test tree, the step:
    - runs `mvn -DskipTests package`;
    - writes the effective POM;
    - runs `build-classpath -DincludeScope=test`;
    - records the main JAR and the `tests` classifier JAR with their members and SHA-256, and the ordered test
      class path, in `artifacts-SIDE.json`. This is what Q6–Q7 read.
- `resolveFrom`: this machine's S-batch Maven mirror, then Maven Central, behind a Maven door.

No earlier receipt was reused: the earlier-work lookup found none for this pair.

## Progress

- Pin job `20261203-224012-pr-commons-collect-7-pin-2b7ed7c2` passed. The input lock is `pinned` with 5 entries and
  no problems. Both revisions carry OpenPGP signatures whose keys (`530AA5F25C25011F` on the parent,
  `B5690EEEBB952194` on the fix) are not among the batch's keys. They are therefore not checked, and each revision is
  pinned by its commit id alone.
- Task jobs submitted (batch `pr-commons-collect-731-1393bc51f5f3`), one job a task: `landed-tests`,
  `caller-runtime`, `attached-test-jar`. The record follows their receipts.
