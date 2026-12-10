# Setup: pr-commons-collect-701-3c0a3c64defd-brief

Setup phase of `verification/projects/apache/commons-collections/701/a70ffd614602fa07d2429d76f77abcd1816d0be9-e218502f9f82237404bbce8e8ba5f81ffb467198/assessments/commission05-first/pr-commons-collect-701-3c0a3c64defd-brief.md` (assessment `commission05-first`, Claude Opus 5.5, 2026-12-10), through `/run-setup`.

## The request reused

Nothing new. The comparison record names an existing request (`setup.created: false`):
`verification/setups/first-attempt-evidence-hardening/request.json`, case `collections-701`, the same pair
(parent `a70ffd614602`, fix `e218502f9f82`). As the brief and the setup prompt say, this setup reuses it and its
receipt. `expand` run for this assessment changed nothing and listed no plan task the case lacks
(`leftAsFiled`: the plan's `observation` pin, exact Temurin 21.0.13+9-LTS, which is the JDK the receipt was
built on). `record --into` accounts for the plan as complete: `landed-tests` (roles `route` and `observation`)
is ready at `tests-run` by receipt `07b014260762`. No pin job and no task job was submitted.

## Decisions, with reasons

- **Q1–Q6 (`shipped-runtime`, `build-proof` / `original-jvm`) rest on the family receipt as it is.** It holds
  each side's original `commons-collections4-4.6.0-SNAPSHOT.jar` and its resolved runtime scope (the brief's
  launch order: that JAR, then `commons-codec-1.22.0.jar`). `python3 jobs/classpath.py write RECEIPT --module .
  --side SIDE` gives the class path. Its level (`tests-run`, 4890 tests run) is more than the six public-caller
  questions need.
- **Q7–Q8 (`published-test-tooling`, role `compile`, task `attached-test-jar`) are NOT prepared.** The plan's
  `environments.compile` and `artifactConsumer` name the task `attached-test-jar` *in the family request*
  (`environments.compile.setup`). That request has no such task, and the `landed-tests` receipt keeps the
  main JAR only (one archive a side), so no `-tests.jar` and no member digest of
  `AbstractMultiSetTest.class` exist yet. `record` does not flag this, because a role that names its own setup is
  left to that setup (`setup.plan_tasks`). I did not add the task. Adding it would change files under
  `verification/setups/first-attempt-evidence-hardening/` (`request.json`, its `tasks.manifest.json`,
  `judgments.json`), and running it would add batch files named for that setup. This phase's landing may write
  none of those: its scope has no setup folder, because `created` is false. One such file would refuse the
  whole landing, and Q1–Q6 with it. An assessment-local request inside this comparison folder doesn't help
  either: its pin batch (`NAME-pin`) is not among the batches this entry may land, and the plan would need a
  revision pointing `compile` at it. The brief leaves Q7–Q8 open anyway ("Keep those questions open pending
  a bound archive reader").
- **A draft is left for whoever may write to the family setup** (the watcher, from the default checkout, or a
  scope that declares that folder): `verification/projects/apache/commons-collections/701/a70ffd614602fa07d2429d76f77abcd1816d0be9-e218502f9f82237404bbce8e8ba5f81ffb467198/assessments/commission05-first/setup-draft/attached-test-jar.task.json` and the step it runs,
  `verification/projects/apache/commons-collections/701/a70ffd614602fa07d2429d76f77abcd1816d0be9-e218502f9f82237404bbce8e8ba5f81ffb467198/assessments/commission05-first/setup-draft/attached_test_jar.py`. That step is #731's `attached-test-jar` step
  (`verification/setups/pr-commons-collect-731-1393bc51f5f3/attached_test_jar.py`) with only the case, the two
  pins, the environment-variable prefix and the file's depth changed. The task passes `setup.problems` against
  the family request in memory, and nothing was written there. No job has run it. To take it up:
  `python3 jobs/setup.py add verification/setups/first-attempt-evidence-hardening/request.json --case collections-701 --task verification/projects/apache/commons-collections/701/a70ffd614602fa07d2429d76f77abcd1816d0be9-e218502f9f82237404bbce8e8ba5f81ffb467198/assessments/commission05-first/setup-draft/attached-test-jar.task.json --missing "the compile role's original tests classifier per pin (Q7-Q8)" --by "..."`,
  then `setup.py tasks`, submit, and `setup.py record` (step 3 and 5 of the skill). Its tools are the lock's
  `jdk-21.0.13-9-LTS` and `maven-3.10.0`, so no new pin is needed.
- **No `setup.py judge` call was recorded.** `judge` writes `judgments.json` and `judgment-events/` in the
  family request's folder, which this phase may not land. The decisions above are recorded on this page only.
- **Routing index.** The brief's generation routing sibling is
  `llm-dlc/loops/pr-commons-collect-701-3c0a3c64defd-brief.routing.json` (SHA-256
  `956e712dad4c847f2456e4bcc6f3572817a25ffecb476353e7c3427334573d15`). Its single focused subject for Q7–Q8 is
  `subject-76beb519ebb5`, and the draft task names it as `routingSubject`. The family request pins no
  `routingIndex`, and this phase cannot add one there. The frozen comparison decision is `verification/projects/apache/commons-collections/701/a70ffd614602fa07d2429d76f77abcd1816d0be9-e218502f9f82237404bbce8e8ba5f81ffb467198/assessments/commission05-first/routing.json`.

## For the domain agent

- Q1–Q6: start at once on the `landed-tests` receipt (JDK 21.0.13+9-LTS, Temurin, exact as the plan pins).
- Q7–Q8: the compile role's handoff reads the family setup, which has no `attached-test-jar`. Expect the gate
  to block that role until the draft above is added and made ready. Record it as the first missing input, as
  the brief asks, and don't treat it as an absent method.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/first-attempt-evidence-hardening/request.json`, its input lock and its receipts (scoped to `collections-701`): write it again rather than edit it.

### What was asked

- collections-701: landed-tests at `tests-run` (parent `a70ffd614602fa07d2429d76f77abcd1816d0be9`, fix `e218502f9f82237404bbce8e8ba5f81ffb467198`), https://github.com/apache/commons-collections/pull/701
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/first-attempt-evidence-hardening/request.json`, asked by the setup agent of llm-dlc/loops/05-first-attempt-evidence-hardening.md (Claude Opus 5.5, effort high), following the /run-setup skill; the input lock is `verification/setups/first-attempt-evidence-hardening/input-lock.json` (pinned, 14 entries).

### What is ready, at which level, by which receipt

- collections-701: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/07b014260762a4dd60e31df3423d4a5c44e0a740905c5f5a7c23509e08c7d98e.json` (1 fetch run and 1 offline run(s), 4890 test(s) executed). Lock entries: `revision:commons-collections@a70ffd614602fa07d2429d76f77abcd1816d0be9`, `revision:commons-collections@e218502f9f82237404bbce8e8ba5f81ffb467198`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261210-034000-first-attempt-eviden-collections-701-land-3da4d0d6`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J3. Commons Codec #434 and Commons Collections #701 each take one template task, landed-tests at tests-run with the runtime closure kept (runtime: true), on Maven 3.10.0 and Temurin 21.0.13+9 as expand read the pins. That one receipt keeps the inputs of a public caller (artifacts-SIDE.json and the resolved runtime scope, which python3 jobs/classpath.py write RECEIPT --module . --side SIDE turns into a class path) apart from the targeted upstream tests (tests-SIDE.json and the JUnit reports of each side). By setup agent of 05 (Claude Opus 5.5, effort high): The brief asks for the caller's inputs and the upstream tests separately. The template records them as separate outputs of one build of each pin, so the caller runs on the same archives whose tests were counted. Codec's landed test Base16Test exists on the parent without the new methods, and its parent-side count is reported as it ran. Collections' landed test AbstractMultiSetTest is abstract and is run through its concrete subclasses. Where the parent lacks a changed test, the template's decision is in tests-parent.json, and the cross-revision public caller observes the parent.
- J4. No private namespace for the negative controls' altered copies was allocated. python3 jobs/pipeline.py storage scratch --owner first-attempt-evidence-hardening --case negative-controls answered 'Set runner.data_root and runner.storage_journal in machine configuration': the proof storage router is not configured on this machine. By setup agent of 05 (Claude Opus 5.5, effort high): The machine's configuration is the operator's, not a setup's. Until it is configured, altered copies of a deployment or receipt are made by the domain work's own jobs in their own output folders, never in verification/readiness/ or a receipt's bundle, and the originals' digests are read again afterwards (the brief's own check). The record says nothing is ready for this.
- J5. Codec #434 and Collections #701 have no comparison record and no plan yet, so the request names no comparison for them and expand wrote no plan task. A comparison the domain work submits names this request and its case (setup.created false, request verification/setups/first-attempt-evidence-hardening/request.json, case codec-434 or collections-701), as Guava #8850's names java-pr-proof-transfer-20, and its plan's roles name the task landed-tests. A plan that names another task is served through setup.py map against this receipt, never by a typed serves entry. By setup agent of 05 (Claude Opus 5.5, effort high): Writing a plan or registering a caller is the domain worker's first attempt, which the brief scores. Setup prepares neutral pins and ready roles and leaves the question, the caller and the expected outcomes to the workers and the evaluator.
- J6. Signatures: jsoup's two commits and the Codec and Collections fixes verify against B5690EEEBB952194 (GitHub's web-flow key, among the batch's keys). The Codec parent 143dd5228c02 and the Collections parent a70ffd614602 are signed by 530AA5F25C25011F, which is not among the batch's keys: they are pinned by their commit ids alone. Guava's two commits carry no signature and are pinned by id. Each fix's first parent is the brief's parent (read from the commit objects in the mirrors). By setup agent of 05 (Claude Opus 5.5, effort high): A key outside the batch's keys is recorded, never looked up (the skill). None of these blocks a pin; the ids are the full 40-character ids of the brief's compare links.

### What a domain agent may and may not rely on

**May rely on:**

- collections-701 landed-tests: ready at `tests-run` by receipt `07b014260762`: the task ran through with no network on the base and the bundle the receipt names, and 4890 test(s) executed.
- revision `6d8d487efc573b132df4e12b94f0f0eea1d31451` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f890da3cb5320745009160065ffe95aeb23b91a1` of commons-codec: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e218502f9f82237404bbce8e8ba5f81ffb467198` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Commons Codec #434 and Commons Collections #701 each take one template task, landed-tests at tests-run with the runtime closure kept (runtime: true), on Maven 3.10.0 and Temurin 21.0.13+9 as expand read the pins. That one receipt keeps the inputs of a public caller (artifacts-SIDE.json and the resolved runtime scope, which python3 jobs/classpath.py write RECEIPT --module . --side SIDE turns into a class path) apart from the targeted upstream tests (tests-SIDE.json and the JUnit reports of each side). (setup agent of 05 (Claude Opus 5.5, effort high): The brief asks for the caller's inputs and the upstream tests separately. The template records them as separate outputs of one build of each pin, so the caller runs on the same archives whose tests were counted. Codec's landed test Base16Test exists on the parent without the new methods, and its parent-side count is reported as it ran. Collections' landed test AbstractMultiSetTest is abstract and is run through its concrete subclasses. Where the parent lacks a changed test, the template's decision is in tests-parent.json, and the cross-revision public caller observes the parent.)
- Codec #434 and Collections #701 have no comparison record and no plan yet, so the request names no comparison for them and expand wrote no plan task. A comparison the domain work submits names this request and its case (setup.created false, request verification/setups/first-attempt-evidence-hardening/request.json, case codec-434 or collections-701), as Guava #8850's names java-pr-proof-transfer-20, and its plan's roles name the task landed-tests. A plan that names another task is served through setup.py map against this receipt, never by a typed serves entry. (setup agent of 05 (Claude Opus 5.5, effort high): Writing a plan or registering a caller is the domain worker's first attempt, which the brief scores. Setup prepares neutral pins and ready roles and leaves the question, the caller and the expected outcomes to the workers and the evaluator.)
- Signatures: jsoup's two commits and the Codec and Collections fixes verify against B5690EEEBB952194 (GitHub's web-flow key, among the batch's keys). The Codec parent 143dd5228c02 and the Collections parent a70ffd614602 are signed by 530AA5F25C25011F, which is not among the batch's keys: they are pinned by their commit ids alone. Guava's two commits carry no signature and are pinned by id. Each fix's first parent is the brief's parent (read from the commit objects in the mirrors). (setup agent of 05 (Claude Opus 5.5, effort high): A key outside the batch's keys is recorded, never looked up (the skill). None of these blocks a pin; the ids are the full 40-character ids of the brief's compare links.)

**May not rely on:**

- revision `143dd5228c02e8ea5db8414aedd9efdb4f9d19ee` of commons-codec is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `a70ffd614602fa07d2429d76f77abcd1816d0be9` of commons-collections is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `1b402e477ebdc9b032cd1761882480a93d75224b` of guava is pinned by its id alone: unsigned (no signature).
- revision `1b402e477ebdc9b032cd1761882480a93d75224b` of guava: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `d0eedd30a2c4f3ac140aefff77444cd2a4beae1c` of guava is pinned by its id alone: unsigned (no signature).
- revision `d0eedd30a2c4f3ac140aefff77444cd2a4beae1c` of guava: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- No private namespace for the negative controls' altered copies was allocated. python3 jobs/pipeline.py storage scratch --owner first-attempt-evidence-hardening --case negative-controls answered 'Set runner.data_root and runner.storage_journal in machine configuration': the proof storage router is not configured on this machine. (setup agent of 05 (Claude Opus 5.5, effort high): The machine's configuration is the operator's, not a setup's. Until it is configured, altered copies of a deployment or receipt are made by the domain work's own jobs in their own output folders, never in verification/readiness/ or a receipt's bundle, and the originals' digests are read again afterwards (the brief's own check). The record says nothing is ready for this.)
