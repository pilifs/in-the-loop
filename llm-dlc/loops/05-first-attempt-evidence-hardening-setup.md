# Setup of 05 · Harden first-attempt evidence on original Java pull requests

The setup phase of [the brief](05-first-attempt-evidence-hardening.md), run through `/run-setup`. The setup agent
is Claude Code on `claude-opus-5-5` at effort `high`, as the brief's front matter configures
(`queue.setup`, `queue.setupEffort`). The queue and the watcher record the setup run ID, the landed SHA and the
record's digest. This page cannot know any of them before it lands.

## Start gate, as found

| Fact | Value |
|---|---|
| Line tip at setup (this workspace's base) | `7587b7335e868767496ce3b4a86f4ef1af2a15c7`, *Bring the review candidates up to the landed reviews* |
| 04's product revision | [04's results](pr-first-attempt-evidence-brief-results.md) name `595a286feea82c187b9800d37aae0f0ebc45ac66`. It landed as `4286893b15dc33772fdc07dffcfb28a0ca9ebf4f` (*Qualify new public selector domains*), with the same tree. Its trailers were rewritten at landing. |
| Qualifier | `first-attempt-evidence/v1`, digest `ab9ed11bfe7c2d67de6f34a49d151c1862493ed3843ca3accc8bf3f1e29dc8e8` per 04's results (`llm-dlc/tools/project_first_evidence.py`) |
| Writer and publication path | 02 and 03's accepted writer: see [03's results](03-event-driven-commits-hardening-results.md). Setup changes nothing there. |
| Remote refs at setup | `origin/develop` `4422181509bc8f613fa59e58a0aaf97d00a74e15`, `origin/main` `0d3841859eb3006ba5cfcc419cef72cd103da09f` |

## What was asked

There is one request for the family:
[`verification/setups/first-attempt-evidence-hardening/request.json`](../../verification/setups/first-attempt-evidence-hardening/request.json).
It is a separate batch from every earlier setup, and it has four cases. The pin job pins all eight revisions
again from the local mirrors and checks their signatures.

| Case | Pins (parent → fix) | What setup prepares |
|---|---|---|
| `codec-434`, Commons Codec #434 | `143dd5228c02…` → `f890da3cb532…` | A new build of each pin through the task template `landed-tests` at `tests-run`, with the runtime closure kept. Maven 3.10.0 on Temurin 21.0.13+9, resolved through the door: this machine's S-batch mirror first, then Maven Central, then Central's snapshot repository. |
| `collections-701`, Commons Collections #701 | `a70ffd614602…` → `e218502f9f82…` | The same. The landed test `AbstractMultiSetTest` is abstract, so the template runs it through its concrete subclasses. |
| `jsoup-2615`, jsoup #2615 | `6d8d487efc57…` → `1eb02ea3948e…` | The pins alone. Both sides are the **original** archives of receipt `acac9f076c1a` from the first setup `pr-jsoup-2615-cc9e90192da1`, which the registered plan and the recorded q6 first stop bind (J1). |
| `guava-8850`, Guava #8850 | `1b402e477ebd…` → `d0eedd30a2c4…` | The pins alone. This case is an archive lookup: the JRE-flavour archives of receipt `cfe8f2b5fe3c` from setup `java-pr-proof-transfer-20`, plus the committed rule and altered bodies in `verification/experiments/java-pr-proof-transfer-20/assurance/` (J2). |

The jobs:

- Pin: `20261210-034000-first-attempt-eviden-pin-b0f59048`. It passed. The lock is
  `verification/setups/first-attempt-evidence-hardening/input-lock.json`, with 14 entries and 0 problems.
- Tasks (batch `first-attempt-evidence-hardening`):
  - `20261210-034000-first-attempt-eviden-codec-434-landed-tes-e9224ab4`, operation `6f034b839b32…`
  - `20261210-034000-first-attempt-eviden-collections-701-land-3da4d0d6`, operation `07b014260762…`
- Clean reader (batch `first-attempt-evidence-hardening-originals`):
  `20261210-035500-first-attempt-eviden-originals-a8dcaca6`. It reads the jsoup and Guava receipts' archives in
  full and writes each side's ordered class path to `verification/setups/first-attempt-evidence-hardening/originals/`.
  It also runs the unit test showing that a member reusing a family request cannot overwrite the family record
  (`ARequestALaterAssessmentReuses.test_member_with_no_original_comparison_retains_family_and_sibling_on_both_outcomes`).

## Original deployments, as read before submitting

Read inline from files this machine holds: `readiness.py status`, `readiness.py entries` and `classpath.py write`.
The clean-reader job repeats these reads.

| Case and side | Archive and SHA-256 | Ordered class path (from the receipt's runtime scope) |
|---|---|---|
| jsoup parent | `jsoup-1.24.1-SNAPSHOT.jar` `364cded82bae1ab4d1e11899b3b795e7c67eae1a42c40f3985692e28ed226eac` | the jar, then `re2j-1.8.jar` `7b52c72156dd…` |
| jsoup fix | `jsoup-1.24.1-SNAPSHOT.jar` `5099abdb829265d10213d330c22361ad52948d538eee7b4fcc337f78db70b437` | the same |
| Guava parent | `guava-999.0.0-HEAD-jre-SNAPSHOT.jar` `ca47ebf92bde3a1fe4e4d0f70af8ae5628cc19047ee16f628489d1063761c3ec` (2,024 entries) | the jar, then `failureaccess-1.0.3`, `listenablefuture-9999.0-empty-to-avoid-conflict-with-guava`, `jspecify-1.0.1`, `error_prone_annotations-2.52.0`, `j2objc-annotations-3.1` |
| Guava fix | `guava-999.0.0-HEAD-jre-SNAPSHOT.jar` `542c679bc96fc102e618143c1900bdea7e8d493a041b492844125cb85a1f2d36` (2,024 entries) | the same |

- Both receipts report `satisfied`: each bundle was read in full against its digest.
- jsoup's four archives hold 1,382 entries in all, combined digest `ab6e669b5fb3…`.
- Guava's two hold 4,048, combined digest `602077171df5…`.
- jsoup's plan pins Temurin 21.0.13+9-LTS (tree `254e8d049c51…`) for every role. Guava's original build ran on Temurin 25.0.5+8-LTS, with Surefire toolchains 11, 17, 21 and 25 and the 27 toolchain its POMs select.
- The private archive holds the original setup jobs' outputs, results and logs as ordinary records, `remote_verified` (`artifacts.py list --job`).
- The clean-reader job `…-originals-a8dcaca6` passed with the same results. Its member-record test ran 1 test, OK. Its result is retained on the default workspace's line (change `ktunyvktppxp`) until the watcher collects it.

## New builds: Codec #434 and Collections #701

Both resolutions passed: one fetch run and one offline run each, with no file from outside the machine's sources.
Each task job passed on the prepared inputs. Their outputs (`out/CASE/landed-tests/tests-SIDE.json`,
`artifacts-SIDE.json`) are staged in the default workspace for the watcher's collect. The archives and class paths
below were read with `readiness.py entries` and `classpath.py write RECEIPT --module . --side SIDE`, with no
exception.

| Case and side | Archive and SHA-256 | Ordered class path | Landed tests: executed / failures / errors / skipped |
|---|---|---|---|
| Codec parent | `commons-codec-1.22.1-SNAPSHOT.jar` `555af88c020a…` (300 entries) | the jar alone | 31 / 0 / 0 / 0 (`Base16Test`, without the landing's new methods) |
| Codec fix | `commons-codec-1.22.1-SNAPSHOT.jar` `53aa87c18c4d…` (300 entries) | the jar alone | 35 / 0 / 0 / 0 (`Base16Test`) |
| Collections parent | `commons-collections4-4.6.0-SNAPSHOT.jar` `4a9f88ce04e9…` (649 entries) | the jar, then `commons-codec-1.22.0.jar` `d164fe79f262…` | 1,088 / 0 / 0 / 33 (the abstract `AbstractMultiSetTest` run through ten concrete subclasses) |
| Collections fix | `commons-collections4-4.6.0-SNAPSHOT.jar` `0ed4780e68e6…` (649 entries) | the same | 1,098 / 0 / 0 / 33 |

- The receipts are `6f034b839b32…` (Codec) and `07b014260762…` (Collections). Both report `satisfied`.
- Every count above is the template's own, read from `tests-SIDE.json`. The skipped tests' names and reasons are in that side's JUnit reports.
- The template also wrote `tests-transplant.json` for each case: the fix's test classes run against the parent's code. That outcome is evaluator material. It is not summarised here, and setup scores nothing.

## Decisions

The judgment calls J1–J6 are in the record below, each with its reason:

- J1: jsoup comes from its original receipt.
- J2: Guava is an archive lookup.
- J3: one template task covers both the caller's inputs and the upstream tests, kept as separate outputs.
- J4: no private namespace could be allocated, because the storage router isn't configured on this machine.
- J5: Codec and Collections have no plan yet, and their comparisons will name this request.
- J6: signatures.

## What waits for a person

- **The proof storage router's configuration** (`runner.data_root`, `runner.storage_journal`), if the negative
  controls are to use a scratch allocation (J4). This is the operator's to set.
- **No source was proposed** by this setup's pin.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/first-attempt-evidence-hardening/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- codec-434: landed-tests at `tests-run` (parent `143dd5228c02e8ea5db8414aedd9efdb4f9d19ee`, fix `f890da3cb5320745009160065ffe95aeb23b91a1`), https://github.com/apache/commons-codec/pull/434
- collections-701: landed-tests at `tests-run` (parent `a70ffd614602fa07d2429d76f77abcd1816d0be9`, fix `e218502f9f82237404bbce8e8ba5f81ffb467198`), https://github.com/apache/commons-collections/pull/701
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/first-attempt-evidence-hardening/request.json`, asked by the setup agent of llm-dlc/loops/05-first-attempt-evidence-hardening.md (Claude Opus 5.5, effort high), following the /run-setup skill; the input lock is `verification/setups/first-attempt-evidence-hardening/input-lock.json` (pinned, 14 entries).

### What is ready, at which level, by which receipt

- codec-434: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6f034b839b32a8d40411d55db99f7b8ed5fbbf63b63a9dbd0d3a7535d245a6aa.json` (1 fetch run and 1 offline run(s), 66 test(s) executed). Lock entries: `revision:commons-codec@143dd5228c02e8ea5db8414aedd9efdb4f9d19ee`, `revision:commons-codec@f890da3cb5320745009160065ffe95aeb23b91a1`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261210-034000-first-attempt-eviden-codec-434-landed-tes-e9224ab4`: recorded-elsewhere.
- collections-701: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/07b014260762a4dd60e31df3423d4a5c44e0a740905c5f5a7c23509e08c7d98e.json` (1 fetch run and 1 offline run(s), 4890 test(s) executed). Lock entries: `revision:commons-collections@a70ffd614602fa07d2429d76f77abcd1816d0be9`, `revision:commons-collections@e218502f9f82237404bbce8e8ba5f81ffb467198`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261210-034000-first-attempt-eviden-collections-701-land-3da4d0d6`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. jsoup-2615: jsoup #2615 is not built again: both sides are served by the original artifacts of its first setup, readiness receipt acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84 (task landed-tests, tests-run, 582 tests executed; job 20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c, request verification/setups/pr-jsoup-2615-cc9e90192da1/request.json, case pr-2615). This request pins the pair again (both commits verified against key B5690EEEBB952194). The successor assessment reuses the first request through its comparison record (setup.created false), as 04's first-evidence-v1 did. By setup agent of 05 (Claude Opus 5.5, effort high): The brief replays the recorded q6 first stop on 'both original JARs'. The registered plan binds jsoup-1.24.1-SNAPSHOT.jar 364cded82bae (parent) and 5099abdb8292 (fix) on Temurin 21.0.13+9-LTS; a new build would give archives that no registration names. The receipt is satisfied here (its bundle read in full against its digest), readiness.py entries reads its 4 archives and 1,382 entries as their digests say, and classpath.py write gives each side [own jar, re2j-1.8.jar 7b52c72156dd] with no exception. Job 20261210-035500-first-attempt-eviden-originals-a8dcaca6 reads the same from a clean reader.
- J2. guava-8850: Guava #8850 is an archive lookup, not a build: both sides are served by the JRE-flavour archives of receipt cfe8f2b5fe3c1bb3355ce4028111819776e8ca31bfdabdd554711e384bccaaba (task landed-tests, tests-run, 814 tests executed; job 20261204-230517-java-pr-proof-transf-p20-guava-8850-lande-45edbf5f, request verification/setups/java-pr-proof-transfer-20/request.json, case p20-guava-8850). The archived rule and altered bodies are the committed verification/experiments/java-pr-proof-transfer-20/assurance/ (rules.py, variants.json, pins.json position 20). The original setup job's outputs, result and logs are in the private archive as ordinary records, remote_verified (outputs 20261204T234048Z-9626161d60effc49, results 20261204T234233Z-350161d5b9ac5cf5 and 20261204T234321Z-22995084df6af29c, logs 20261204T234048Z-8959414e62a6bcf9). This request pins the pair again (both commits carry no signature). By setup agent of 05 (Claude Opus 5.5, effort high): The brief asks for zero new Guava proof jobs and review-only reuse of the authentic certificate, which binds guava-999.0.0-HEAD-jre-SNAPSHOT.jar ca47ebf92bde (parent) and 542c679bc96f (fix): the assurance pins name exactly these, with 2,024 entries a side. The receipt is satisfied here, its two entry lists read in full, and each side's ordered class path is the jar then failureaccess-1.0.3, listenablefuture-9999.0-empty, jspecify-1.0.1, error_prone_annotations-2.52.0, j2objc-annotations-3.1, with no exception. Job 20261210-035500-first-attempt-eviden-originals-a8dcaca6 reads the same from a clean reader.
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
- collections-701 landed-tests: ready at `tests-run` by receipt `07b014260762`: the task ran through with no network on the base and the bundle the receipt names, and 4890 test(s) executed.
- collections-701 landed-tests: at the fix, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 07b014260762 --module MODULE`), not by hand.
- collections-701 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- collections-701 landed-tests: at the parent, the runtime closure was kept: .: 1 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 07b014260762 --module MODULE`), not by hand.
- collections-701 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- revision `6d8d487efc573b132df4e12b94f0f0eea1d31451` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1eb02ea3948ea7bc2aaac4019f615736f266828f` of jsoup: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f890da3cb5320745009160065ffe95aeb23b91a1` of commons-codec: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e218502f9f82237404bbce8e8ba5f81ffb467198` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- jsoup-2615: jsoup #2615 is not built again: both sides are served by the original artifacts of its first setup, readiness receipt acac9f076c1a663c3f46aac3eda095c7add1f4dfb1921af7db2ee1dc6e5feb84 (task landed-tests, tests-run, 582 tests executed; job 20261203-224225-pr-jsoup-2615-cc9e90-pr-2615-landed-tests-02ae750c, request verification/setups/pr-jsoup-2615-cc9e90192da1/request.json, case pr-2615). This request pins the pair again (both commits verified against key B5690EEEBB952194). The successor assessment reuses the first request through its comparison record (setup.created false), as 04's first-evidence-v1 did. (setup agent of 05 (Claude Opus 5.5, effort high): The brief replays the recorded q6 first stop on 'both original JARs'. The registered plan binds jsoup-1.24.1-SNAPSHOT.jar 364cded82bae (parent) and 5099abdb8292 (fix) on Temurin 21.0.13+9-LTS; a new build would give archives that no registration names. The receipt is satisfied here (its bundle read in full against its digest), readiness.py entries reads its 4 archives and 1,382 entries as their digests say, and classpath.py write gives each side [own jar, re2j-1.8.jar 7b52c72156dd] with no exception. Job 20261210-035500-first-attempt-eviden-originals-a8dcaca6 reads the same from a clean reader.)
- guava-8850: Guava #8850 is an archive lookup, not a build: both sides are served by the JRE-flavour archives of receipt cfe8f2b5fe3c1bb3355ce4028111819776e8ca31bfdabdd554711e384bccaaba (task landed-tests, tests-run, 814 tests executed; job 20261204-230517-java-pr-proof-transf-p20-guava-8850-lande-45edbf5f, request verification/setups/java-pr-proof-transfer-20/request.json, case p20-guava-8850). The archived rule and altered bodies are the committed verification/experiments/java-pr-proof-transfer-20/assurance/ (rules.py, variants.json, pins.json position 20). The original setup job's outputs, result and logs are in the private archive as ordinary records, remote_verified (outputs 20261204T234048Z-9626161d60effc49, results 20261204T234233Z-350161d5b9ac5cf5 and 20261204T234321Z-22995084df6af29c, logs 20261204T234048Z-8959414e62a6bcf9). This request pins the pair again (both commits carry no signature). (setup agent of 05 (Claude Opus 5.5, effort high): The brief asks for zero new Guava proof jobs and review-only reuse of the authentic certificate, which binds guava-999.0.0-HEAD-jre-SNAPSHOT.jar ca47ebf92bde (parent) and 542c679bc96f (fix): the assurance pins name exactly these, with 2,024 entries a side. The receipt is satisfied here, its two entry lists read in full, and each side's ordered class path is the jar then failureaccess-1.0.3, listenablefuture-9999.0-empty, jspecify-1.0.1, error_prone_annotations-2.52.0, j2objc-annotations-3.1, with no exception. Job 20261210-035500-first-attempt-eviden-originals-a8dcaca6 reads the same from a clean reader.)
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
