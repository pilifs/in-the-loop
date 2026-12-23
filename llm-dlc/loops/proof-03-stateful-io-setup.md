# Setup for `proof-03-stateful-io`

This is the setup phase of [`briefs/accepted/proof-03-stateful-io.md`](../../briefs/accepted/proof-03-stateful-io.md) (Prove what a reader consumed and what remains). There is one setup request for the whole batch: [`verification/setups/proof-03-stateful-io/request.json`](../../verification/setups/proof-03-stateful-io/request.json). The brief has no `.routing.json` sibling.

## What was asked and decided

All seven PRs (**I1–I7**) are configured with the `landed-tests` task template at readiness level `tests-run` and `"runtime": true` so the domain agent receives both verified landed-test execution and each changed module's sibling JARs and resolved runtime classpath closure (judgment call **J3**):

| Case | PR | Parent → Fix | Build / JDK | Notes |
|---|---|---|---|---|
| **I1** | `apache/commons-io` #860 | `cfe19ad9dcc9` → `e806e6b59269` | Maven 3.10.0, JDK 21 | Existing `apache/commons-io` profile |
| **I2** | `apache/commons-io` #931 | `31cc5e824df9` → `1af75d36371f` | Maven 3.10.0, JDK 21 | Existing `apache/commons-io` profile (`AbstractCharacterFilterReaderTest` added on fix; parent build-only) |
| **I3** | `google/jimfs` #435 | `f0dcab50faa6` → `0e5725b4d44e` | Maven 3.10.0, JDK 21 | **J1**: template `jdk=21` (POM has `java.version=1.8`, but declares Error Prone 2.41.0 and `maven-bundle-plugin` 6.0.0 under `jdk17-plus`; CI runs JDK 21) |
| **I4** | `apache/commons-compress` #725 | `a7a749f028a3` → `befbfe070270` | Maven 3.10.0, JDK 21 | **J2**: template `jdk=21` matching Apache Commons profiles; `rebuild` reconstructs `commons-io:commons-io:2.21.0-SNAPSHOT` from `apache/commons-io` `master` (resolved by `REBUILD_RULE` to `e19519ad1a61ec6852601d28ffe94a8967e4e3e0`, matching Example 553) |
| **I5** | `spring-projects/spring-boot` #52593 | `a938beab5f1d` → `979ccd4e9ff5` | Gradle 9.9.1, JDK 25 | Existing `spring-projects/spring-boot` profile (`skip-buildsrc-tests`) |
| **I6** | `spring-projects/spring-framework` #37531 | `a38ebf4b7cff` → `18860f5732ac` | Gradle 9.8.1, JDK 25 (toolchains 17/21/25) | Existing `spring-projects/spring-framework` profile |
| **I7** | `apache/avro` #2282 | `4ec81bd0cdc8` → `3ea027ac26b4` | Maven 3.10.0, JDK 21 (toolchains 11/17/21) | Existing `apache/avro` profile |

## Pinning note (product limitation)

The first pin job (`20261223-224500-proof-03-stateful-io-pin-ec36943f`) passed and unshallowed three bare mirrors under `~/.cache/in-the-loop/git-mirrors/`, writing `"how": "unshallowed"` (`jobs/setup.py:634`). `setup.py lock` rejected that value against `jobs/schema/input-lock.schema.json`, whose enum currently lists only `["held", "cloned", "fetched"]`. Resubmitting the pin job (`20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta`) once all six mirrors were full produced a clean lock (`28` entries, `0` problems, **J4**). Fixing `input-lock.schema.json` belongs to a product change outside setup.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-03-stateful-io/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- I1: landed-tests at `tests-run` (parent `cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0`, fix `e806e6b5926993ec6348a78542b1e1377a765e88`), https://github.com/apache/commons-io/pull/860
- I2: landed-tests at `tests-run` (parent `31cc5e824df9726d08cf5ee8154c1721abc2668d`, fix `1af75d36371fb56603cccca8bfd8083f5c97d6f2`), https://github.com/apache/commons-io/pull/931
- I3: landed-tests at `tests-run` (parent `f0dcab50faa6626b9275d6604a89d7debfff3677`, fix `0e5725b4d44ec51d54fba15336aa23147c1bedc7`), https://github.com/google/jimfs/pull/435
- I4: landed-tests at `tests-run` (parent `a7a749f028a38a07c6b3765a4b2c3607b1ab6e71`, fix `befbfe070270f61c29e032b51363dfc8c8ef51f1`), https://github.com/apache/commons-compress/pull/725
- I4: rebuilt-inputs at `builds` (parent `a7a749f028a38a07c6b3765a4b2c3607b1ab6e71`, fix `befbfe070270f61c29e032b51363dfc8c8ef51f1`), https://github.com/apache/commons-compress/pull/725
- I5: landed-tests at `tests-run` (parent `a938beab5f1d370f63d62ce78f3ab029f868bd03`, fix `979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f`), https://github.com/spring-projects/spring-boot/pull/52593
- I6: landed-tests at `tests-run` (parent `a38ebf4b7cffe5946e07d0fb8ef2d7dc0ec9bbe3`, fix `18860f5732ac4bccdd26bb4254f23ec57f4bd99c`), https://github.com/spring-projects/spring-framework/pull/37531
- I7: landed-tests at `tests-run` (parent `4ec81bd0cdc8615e833582f257684cb61c892578`, fix `3ea027ac26b41edc0f08fd8c042ee918c523bdac`), https://github.com/apache/avro/pull/2282
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/proof-03-stateful-io/request.json`, asked by the setup agent of briefs/accepted/proof-03-stateful-io.md, following the /run-setup skill; the input lock is `verification/setups/proof-03-stateful-io/input-lock.json` (pinned, 28 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- I1: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-52cff5ff93e4-i1-build-the-jars-a for readiness 52cff5ff93e4 has not finished
- I2: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-58095a198139-i2-build-the-jars-a for readiness 58095a198139 has not finished
- I3: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-8f003236ff24-i3-build-the-jars-a for readiness 8f003236ff24 has not finished
- I4: rebuilt-inputs at `builds`: waiting: resolution job 20261223-225455-resolve-47a515cc9182-i4-rebuild-its-unre for readiness 47a515cc9182 has not finished
- I5: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-45c35ca1e42d-i5-build-the-jars-a for readiness 45c35ca1e42d has not finished
- I6: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-cba08a608b53-i6-build-the-jars-a for readiness cba08a608b53 has not finished
- I7: landed-tests at `tests-run`: waiting: resolution job 20261223-225455-resolve-0123a6c072d8-i7-build-the-jars-a for readiness 0123a6c072d8 has not finished
- I4: landed-tests: its rebuilt inputs are not ready: the task rebuilt-inputs (operation 47a515cc9182) is not resolved yet

### The judgment calls, and by whom

- J1. I3: Run Google Jimfs #435 Maven build on JDK 21 (template jdk=21) while preserving the POM's 1.8 source/target. By setup agent (proof-03-stateful-io): google/jimfs has no repository profile yet and its POM sets java.version=1.8, causing auto-detection to pick JDK 8, whereas pom.xml declares error_prone_core 2.41.0 and maven-bundle-plugin 6.0.0 (jdk17-plus profile) and CI runs on JDK 21 (as did Example 550).
- J2. I4: Run Apache Commons Compress #725 and its rebuilt Commons IO 2.21.0-SNAPSHOT input on JDK 21, reconstructing commons-io:commons-io:2.21.0-SNAPSHOT from apache/commons-io master via case.rebuild. By setup agent (proof-03-stateful-io): Both Commons Compress pins declare commons-io:commons-io:2.21.0-SNAPSHOT, which is not served by public repositories or local mirrors; rebuilding via REBUILD_RULE at or before the fix commit preserves a common Commons IO dependency across both sides (as the brief requires), and JDK 21 matches all existing Apache Commons profiles including commons-io.
- J3. Configure all seven cases (I1-I7) with the landed-tests template at level tests-run and runtime=true. By setup agent (proof-03-stateful-io): The brief requires both original artifacts, JDK, ordered runtime classpaths, and working callers for all seven PRs; landed-tests with runtime=true verifies the landed regression tests and captures each changed module's sibling JARs and resolved runtime closure.
- J4. Resubmitted the pin job (20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta) after the first pin unshallowed three bare mirrors. By setup agent (proof-03-stateful-io): Pin job 20261223-224500-proof-03-stateful-io-pin-ec36943f legitimately unshallowed three shallow mirrors and emitted how='unshallowed' (jobs/setup.py:634), which jobs/schema/input-lock.schema.json rejects because its enum only lists held/cloned/fetched. Now that all six mirrors are full (shallow=false), re-running the pin job produces a valid lock without modifying jobs/.

**Not yet in a build profile:**

- I3: its own setting is in no build profile (jdk: 21). Propose the change to `jobs/profiles/google/jimfs.json` in `profile-proposal.json` with its reason, revisions and judgment.
- I4: its own setting is in no build profile (jdk: 21; inputRepositories: apache/commons-io). Propose the change to `jobs/profiles/apache/commons-compress.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- revision `e806e6b5926993ec6348a78542b1e1377a765e88` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1af75d36371fb56603cccca8bfd8083f5c97d6f2` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `befbfe070270f61c29e032b51363dfc8c8ef51f1` of commons-compress: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a38ebf4b7cffe5946e07d0fb8ef2d7dc0ec9bbe3` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- I3: Run Google Jimfs #435 Maven build on JDK 21 (template jdk=21) while preserving the POM's 1.8 source/target. (setup agent (proof-03-stateful-io): google/jimfs has no repository profile yet and its POM sets java.version=1.8, causing auto-detection to pick JDK 8, whereas pom.xml declares error_prone_core 2.41.0 and maven-bundle-plugin 6.0.0 (jdk17-plus profile) and CI runs on JDK 21 (as did Example 550).)
- I4: Run Apache Commons Compress #725 and its rebuilt Commons IO 2.21.0-SNAPSHOT input on JDK 21, reconstructing commons-io:commons-io:2.21.0-SNAPSHOT from apache/commons-io master via case.rebuild. (setup agent (proof-03-stateful-io): Both Commons Compress pins declare commons-io:commons-io:2.21.0-SNAPSHOT, which is not served by public repositories or local mirrors; rebuilding via REBUILD_RULE at or before the fix commit preserves a common Commons IO dependency across both sides (as the brief requires), and JDK 21 matches all existing Apache Commons profiles including commons-io.)
- Configure all seven cases (I1-I7) with the landed-tests template at level tests-run and runtime=true. (setup agent (proof-03-stateful-io): The brief requires both original artifacts, JDK, ordered runtime classpaths, and working callers for all seven PRs; landed-tests with runtime=true verifies the landed regression tests and captures each changed module's sibling JARs and resolved runtime closure.)
- Resubmitted the pin job (20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta) after the first pin unshallowed three bare mirrors. (setup agent (proof-03-stateful-io): Pin job 20261223-224500-proof-03-stateful-io-pin-ec36943f legitimately unshallowed three shallow mirrors and emitted how='unshallowed' (jobs/setup.py:634), which jobs/schema/input-lock.schema.json rejects because its enum only lists held/cloned/fetched. Now that all six mirrors are full (shallow=false), re-running the pin job produces a valid lock without modifying jobs/.)

**May not rely on:**

- I1 landed-tests: no readiness yet (waiting).
- I2 landed-tests: no readiness yet (waiting).
- I3 landed-tests: no readiness yet (waiting).
- I4 rebuilt-inputs: no readiness yet (waiting).
- I5 landed-tests: no readiness yet (waiting).
- I6 landed-tests: no readiness yet (waiting).
- I7 landed-tests: no readiness yet (waiting).
- I4 landed-tests: no readiness yet (its rebuilt inputs are not ready: the task rebuilt-inputs (operation 47a515cc9182) is not resolved yet).
- revision `cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `31cc5e824df9726d08cf5ee8154c1721abc2668d` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `f0dcab50faa6626b9275d6604a89d7debfff3677` of jimfs is pinned by its id alone: unsigned (no signature).
- revision `0e5725b4d44ec51d54fba15336aa23147c1bedc7` of jimfs is pinned by its id alone: unsigned (no signature).
- revision `a7a749f028a38a07c6b3765a4b2c3607b1ab6e71` of commons-compress is pinned by its id alone: unsigned (no signature).
- revision `a938beab5f1d370f63d62ce78f3ab029f868bd03` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `18860f5732ac4bccdd26bb4254f23ec57f4bd99c` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `4ec81bd0cdc8615e833582f257684cb61c892578` of avro is pinned by its id alone: signature not-checked (the signature is this content's and its key has expired: whether it counts is a person's to say).
- revision `3ea027ac26b41edc0f08fd8c042ee918c523bdac` of avro is pinned by its id alone: signature not-checked (the signature is this content's and its key has expired: whether it counts is a person's to say).
- revision `e19519ad1a61ec6852601d28ffe94a8967e4e3e0` of commons-io is pinned by its id alone: unsigned (no signature).
