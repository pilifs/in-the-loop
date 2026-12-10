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
