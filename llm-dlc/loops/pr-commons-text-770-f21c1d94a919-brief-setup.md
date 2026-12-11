# Setup: apache/commons-text#770 (DamerauLevenshteinDistance value equality)

Setup phase for [the brief](pr-commons-text-770-f21c1d94a919-brief.md). One request,
[`verification/setups/pr-commons-text-770-f21c1d94a919/request.json`](../../verification/setups/pr-commons-text-770-f21c1d94a919/request.json),
case `pr-770`, parent `52c1e545be7c`, fix `14657580972a`.

## What was asked

- `landed-tests` at `tests-run`: the task template (`jobs/case_task.py`) with the runtime closure kept. It builds both
  pins and runs the landed `DamerauLevenshteinDistanceTest`, at the fix and on the parent's own copy.
- `caller-runtime` at `builds`: the plan's route, observation and checker task (subject `subject-35d5acf78d59`). Each
  pin's original main JAR and its ordered runtime scope on JDK 21, for 770.1–770.5 and 770.8 and the formal attempt.
- `attached-test-jar` at `builds`: the plan's compile task (subject `subject-a01f163e392e`), a step of the setup's own
  ([`attached_test_jar.py`](../../verification/setups/pr-commons-text-770-f21c1d94a919/attached_test_jar.py), adapted
  from the #731 setup). Each pin's own `-tests.jar` and main JAR with member inventories and SHA-256, and the ordered
  test class path (JUnit parameterized), for 770.6–770.7. The template leaves `-tests.jar` out, hence the own step.
- Maven 3.10.0 and Temurin JDK 21.0.13 on this machine. Resolution goes through a Maven door: the S-batch mirror on
  this machine first, then Maven Central.

## What was decided

The judgment calls J1–J4 are in the record below: the mirror path, the three tasks, the build configuration, and no
reuse of earlier receipts.
