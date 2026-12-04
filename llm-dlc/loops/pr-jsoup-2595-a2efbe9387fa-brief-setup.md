# Setup: pr-jsoup-2595-a2efbe9387fa

The setup phase of [`pr-jsoup-2595-a2efbe9387fa-brief.md`](pr-jsoup-2595-a2efbe9387fa-brief.md) (jhy/jsoup#2595,
ASCII name folding and control characters), done through `/run-setup`.

## What was asked

One request, the brief's own: [`verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/request.json),
case `pr-2595`, its immutable pair unchanged (parent `e333f6b60e216f31869aaad99e7146ee41dbae7b`, fix
`444c5a5d9ebf958aa5e834841455bf74384b9297`).

- **landed-tests** (the plan's `caller-runtime`, subject `subject-edc1f49c109d`): the task template with
  `runtime: true`, at `tests-run`. Each pin's root `org.jsoup:jsoup:1.24.1-SNAPSHOT` multi-release JAR, its resolved
  runtime scope in order, the JVM identified, and the eight landed test classes run at the fix (and at the parent
  where its copies run). For J1 to J11.
- **package-compatibility** (the plan's compile task, subject `subject-f534c12bd008`): a hand-written task at
  `builds`. At each pin, `mvn -X -DskipTests package` at the root with japicmp-maven-plugin 0.26.1:cmp left on. It
  keeps the effective model, the mojo's configuration and output lines, the japicmp reports, the whole log, and the
  candidate and baseline JARs with their digests and entries. Its step is
  [`package_compatibility.py`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/package_compatibility.py). For B1
  and B2. The template cannot serve here because it skips japicmp.
- Tools: Temurin 21.0.13+9 and Maven 3.10.0, both on this machine, the same on both pins.
- Resolution goes to this machine's S-batch Maven mirror first, then Maven Central.
- The routing index `llm-dlc/loops/pr-jsoup-2595-a2efbe9387fa-brief.routing.json` is recorded by its SHA-256. The three
  `scope` rows need no task.

## What was decided

See [`judgments.json`](../../verification/setups/pr-jsoup-2595-a2efbe9387fa/judgments.json), which has J1 to J5:

- J1: the request's mirror path, corrected to the one this machine holds.
- J2: landed-tests stands for `caller-runtime`. The #2596 receipt is not reused: it is for another pair.
- J3: the japicmp task, and why it skips tests and nothing else.
- J4: Central and the local mirror only.
- J5: no tasks for the scope rows.

## Setup record

Not written yet: the pin job (batch `pr-jsoup-2595-a2efbe9387fa-pin`) has to run first.
