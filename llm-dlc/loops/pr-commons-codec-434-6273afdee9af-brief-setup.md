# Setup: pr-commons-codec-434-6273afdee9af (commission05-roundtrip)

The brief is `verification/projects/apache/commons-codec/434/143dd5228c02e8ea5db8414aedd9efdb4f9d19ee-f890da3cb5320745009160065ffe95aeb23b91a1/assessments/commission05-roundtrip/pr-commons-codec-434-6273afdee9af-brief.md`.

## What was asked

The comparison record has `setup.created: false`. It names the earlier request
`verification/setups/first-attempt-evidence-hardening/request.json`, case `codec-434`, for the same pair of
revisions (parent `143dd5228c02e8ea5db8414aedd9efdb4f9d19ee`, fix `f890da3cb5320745009160065ffe95aeb23b91a1`).
The brief names the same request, case and task. This setup reuses that request unchanged and writes no new one,
as the skill says for a reused request. The predecessor assessment `commission05-first` reused it the same way.

The plan (`plan.json` in the comparison's folder) names one task, `landed-tests`. It is `route.setupTask` and the
task of all three roles, `observation`, `compile` and `checker`. Each role pins Eclipse Adoptium `21.0.13+9-LTS`
exactly (tree `254e8d04…`) and the two original JARs, parent `555af88c…` and fix `53aa87c1…`. The request's
case already has a task of that name at level `tests-run`. It was built from the task template with the
`runtime` option, which keeps each side's runtime closure for the public caller. Its JDK is
`jdk-21.0.13-9-LTS` and its build tool is Maven 3.10.0.

`setup.py expand` on the request changed nothing (`changed: false`). It lists no plan task that the request lacks
(`planTasksItLacks: []`) and carries the plan's three JDK pins as read (`leftAsFiled`). No pin, task job or
fallback was submitted. Nothing was fetched or built in this session.

## Decisions

- **Reuse the earlier receipt for `landed-tests`, and ask for nothing again.** The brief's claims RT.1–RT.6,
  RT.keys and RT.strict are in-process calls to the shipped public byte-array API of the two original JARs, on
  the pinned JDK. The new caller is compiled against the same JARs, and RT.strict's checker runs on the same
  deployments. Receipt `6f034b839b32` is at `tests-run`, with 66 tests executed offline, and it keeps each
  side's runtime closure (`artifacts-SIDE.json`). `record` (below) accounts for each of the plan's roles
  against that receipt. So no `map` and no plan revision is needed.
- **Routing index.** The generated brief's routing sibling is
  `llm-dlc/loops/pr-commons-codec-434-6273afdee9af-brief.routing.json`, SHA-256
  `8c823cab7730287b3861c2595f9deb7f67bb56d4b8cbdc9d4b1b4760ecb89d14`. Its one position is this pair, with the
  decision `build-proof`. Only `subject-9e72d8efff47` (shipped runtime, `Base16.java`, `original-jvm`) is
  executable, and `landed-tests` serves it. The other two rows, `subject-4ad396ecf24c` (`changes.xml`) and
  `subject-13d7c265c931` (`Base16Test.java`), are `scope` / `pinned-source`. They need only the pinned blobs,
  which the mirror holds, and no task. The decision is not `focused`, so no task needs a `routingSubject`. The
  shared request names no `routingIndex`, and this phase may not change it. A `routingIndex` there would also
  apply to the request's other cases. So the index is recorded here instead.
- **I recorded no new `setup.py judge` call.** On a reused request, `judge` writes into the earlier request's
  folder (`verification/setups/first-attempt-evidence-hardening/`), which this phase may not land changes to. The
  decisions above are recorded here. The earlier setup's calls J3–J6 still apply and appear in the record below.
  J4 records that no private namespace was allocated for altered copies, because the proof storage router is
  not configured on this machine. That applies to this brief's qualifier challenges too: the three altered
  copies (emptied selectors, landing removed, key 255 duplicated) are made by the domain work's own jobs in their
  own output folders. The originals' digests are read again afterwards.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/first-attempt-evidence-hardening/request.json`, its input lock and its receipts (scoped to `codec-434`): write it again rather than edit it.

### What was asked

- codec-434: landed-tests at `tests-run` (parent `143dd5228c02e8ea5db8414aedd9efdb4f9d19ee`, fix `f890da3cb5320745009160065ffe95aeb23b91a1`), https://github.com/apache/commons-codec/pull/434
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/first-attempt-evidence-hardening/request.json`, asked by the setup agent of llm-dlc/loops/05-first-attempt-evidence-hardening.md (Claude Opus 5.5, effort high), following the /run-setup skill; the input lock is `verification/setups/first-attempt-evidence-hardening/input-lock.json` (pinned, 14 entries).

### What is ready, at which level, by which receipt

- codec-434: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6f034b839b32a8d40411d55db99f7b8ed5fbbf63b63a9dbd0d3a7535d245a6aa.json` (1 fetch run and 1 offline run(s), 66 test(s) executed). Lock entries: `revision:commons-codec@143dd5228c02e8ea5db8414aedd9efdb4f9d19ee`, `revision:commons-codec@f890da3cb5320745009160065ffe95aeb23b91a1`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261210-034000-first-attempt-eviden-codec-434-landed-tes-e9224ab4`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J3. Commons Codec #434 and Commons Collections #701 each take one template task, landed-tests at tests-run with the runtime closure kept (runtime: true), on Maven 3.10.0 and Temurin 21.0.13+9 as expand read the pins. That one receipt keeps the inputs of a public caller (artifacts-SIDE.json and the resolved runtime scope, which python3 jobs/classpath.py write RECEIPT --module . --side SIDE turns into a class path) apart from the targeted upstream tests (tests-SIDE.json and the JUnit reports of each side). By setup agent of 05 (Claude Opus 5.5, effort high): The brief asks for the caller's inputs and the upstream tests separately. The template records them as separate outputs of one build of each pin, so the caller runs on the same archives whose tests were counted. Codec's landed test Base16Test exists on the parent without the new methods, and its parent-side count is reported as it ran. Collections' landed test AbstractMultiSetTest is abstract and is run through its concrete subclasses. Where the parent lacks a changed test, the template's decision is in tests-parent.json, and the cross-revision public caller observes the parent.
- J4. No private namespace for the negative controls' altered copies was allocated. python3 jobs/pipeline.py storage scratch --owner first-attempt-evidence-hardening --case negative-controls answered 'Set runner.data_root and runner.storage_journal in machine configuration': the proof storage router is not configured on this machine. By setup agent of 05 (Claude Opus 5.5, effort high): The machine's configuration is the operator's, not a setup's. Until it is configured, altered copies of a deployment or receipt are made by the domain work's own jobs in their own output folders, never in verification/readiness/ or a receipt's bundle, and the originals' digests are read again afterwards (the brief's own check). The record says nothing is ready for this.
- J5. Codec #434 and Collections #701 have no comparison record and no plan yet, so the request names no comparison for them and expand wrote no plan task. A comparison the domain work submits names this request and its case (setup.created false, request verification/setups/first-attempt-evidence-hardening/request.json, case codec-434 or collections-701), as Guava #8850's names java-pr-proof-transfer-20, and its plan's roles name the task landed-tests. A plan that names another task is served through setup.py map against this receipt, never by a typed serves entry. By setup agent of 05 (Claude Opus 5.5, effort high): Writing a plan or registering a caller is the domain worker's first attempt, which the brief scores. Setup prepares neutral pins and ready roles and leaves the question, the caller and the expected outcomes to the workers and the evaluator.
- J6. Signatures: jsoup's two commits and the Codec and Collections fixes verify against B5690EEEBB952194 (GitHub's web-flow key, among the batch's keys). The Codec parent 143dd5228c02 and the Collections parent a70ffd614602 are signed by 530AA5F25C25011F, which is not among the batch's keys: they are pinned by their commit ids alone. Guava's two commits carry no signature and are pinned by id. Each fix's first parent is the brief's parent (read from the commit objects in the mirrors). By setup agent of 05 (Claude Opus 5.5, effort high): A key outside the batch's keys is recorded, never looked up (the skill). None of these blocks a pin; the ids are the full 40-character ids of the brief's compare links.

### What a domain agent may and may not rely on

**May rely on:**

- codec-434 landed-tests: ready at `tests-run` by receipt `6f034b839b32`: the task ran through with no network on the base and the bundle the receipt names, and 66 test(s) executed.
- codec-434 landed-tests: at the fix, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6f034b839b32 --module MODULE`), not by hand.
- codec-434 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- codec-434 landed-tests: at the parent, the runtime closure was kept: .: 0 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6f034b839b32 --module MODULE`), not by hand.
- codec-434 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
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
