# Setup for `proof-03-stateful-io`

This is the setup phase of [`briefs/accepted/proof-03-stateful-io.md`](../../briefs/accepted/proof-03-stateful-io.md) (Prove what a reader consumed and what remains). There is one setup request for the whole batch: [`verification/setups/proof-03-stateful-io/request.json`](../../verification/setups/proof-03-stateful-io/request.json). The brief has no `.routing.json` sibling.

**Outcome:** All **8** requested tasks across all **7** PRs (**I1–I7**) are **ready** (0 withheld): every PR's `landed-tests` task is ready at `tests-run` with its runtime closure kept (`runtime: true`), and `I4`'s `rebuilt-inputs` task is ready at `builds`. Upstream test discrimination on transplant is confirmed for **I1–I6**; for **I7** (`apache/avro` #2282), transplant does not build because `BigDecimalConversion` is a new API absent on the parent (as the brief notes).

## What was asked and decided

All seven PRs (**I1–I7**) are configured with the `landed-tests` task template at readiness level `tests-run` and `"runtime": true` so the domain agent receives both verified landed-test execution and each changed module's sibling JARs and resolved runtime classpath closure (judgment call **J3**):

| Case | PR | Parent → Fix | Build / JDK | Status / Receipt | Notes |
|---|---|---|---|---|---|
| **I1** | `apache/commons-io` #860 | `cfe19ad9dcc9` → `e806e6b59269` | Maven 3.10.0, JDK 21 | Ready (`tests-run`, 35 tests, `52cff5ff93e4`) | Existing `apache/commons-io` profile; transplant fails (3/19) |
| **I2** | `apache/commons-io` #931 | `31cc5e824df9` → `1af75d36371f` | Maven 3.10.0, JDK 21 | Ready (`tests-run`, 28 tests, `58095a198139`) | Existing `apache/commons-io` profile; parent build-only (`AbstractCharacterFilterReaderTest` added on fix), transplant fails (16/28) |
| **I3** | `google/jimfs` #435 | `f0dcab50faa6` → `0e5725b4d44e` | Maven 3.10.0, JDK 21 | Ready (`tests-run`, 230 tests, `8f003236ff24`) | **J1**: template `jdk=21` (POM declares Error Prone 2.41.0 and `maven-bundle-plugin` 6.0.0 under `jdk17-plus`; CI runs JDK 21); transplant fails (1/116) |
| **I4** | `apache/commons-compress` #725 | `a7a749f028a3` → `befbfe070270` | Maven 3.10.0, JDK 21 | Ready (`builds` `47a515cc9182`; `tests-run`, 19 tests, `255da4bf33d4`) | **J2**: template `jdk=21`; `rebuild` reconstructs `commons-io:commons-io:2.21.0-SNAPSHOT` from `apache/commons-io` `master` at `e19519ad1a61` (tree `622d33228fbf`), shared by both sides; transplant fails (1/10) |
| **I5** | `spring-projects/spring-boot` #52593 | `a938beab5f1d` → `979ccd4e9ff5` | Gradle 9.9.1, JDK 25 | Ready (`tests-run`, 18 tests, `45c35ca1e42d`) | Existing `spring-projects/spring-boot` profile (`skip-buildsrc-tests`); transplant fails (2/10) |
| **I6** | `spring-projects/spring-framework` #37531 | `a38ebf4b7cff` → `18860f5732ac` | Gradle 9.8.1, JDK 25 (toolchains 17/21/25) | Ready (`tests-run`, 52 tests, `cba08a608b53`) | Existing `spring-projects/spring-framework` profile; transplant fails (1/27) |
| **I7** | `apache/avro` #2282 | `4ec81bd0cdc8` → `3ea027ac26b4` | Maven 3.10.0, JDK 21 (toolchains 11/17/21) | Ready (`tests-run`, 108 tests, `a3ba1b155c3f`) | **J5** (retry 1 of 2): added `-Dremoteresources.skip=true` to bypass Maven Central's 2007 `.pom.sha1` mismatch on `org.apache:apache-resource-bundles:2.pom` pulled in only by `maven-remote-resources-plugin` under `org.apache:apache:29`; transplant does not build because the new converter is absent on the parent |

## Reusable build profile proposals

[`verification/setups/proof-03-stateful-io/profile-proposal.json`](../../verification/setups/proof-03-stateful-io/profile-proposal.json) proposes three complete profiles validated with `setup.py check`:

- `google/jimfs` (`tool: "maven"`, `jdk: 21`, **J1**)
- `apache/commons-compress` (`tool: "maven"`, `jdk: 21`, `inputRepositories` for `github.com/apache/commons-io` providing `commons-io:commons-io`, **J2**)
- `apache/avro` (adding `skip-remote-resources-old-apache-parent` with `-Dremoteresources.skip=true` when root `pom.xml` inherits from `org.apache:apache` <= 29, **J5**)

## Pinning note (product limitation)

The first pin job (`20261223-224500-proof-03-stateful-io-pin-ec36943f`) passed and unshallowed three bare mirrors under `~/.cache/in-the-loop/git-mirrors/`, writing `"how": "unshallowed"` (`jobs/setup.py:634`). `setup.py lock` rejected that value against `jobs/schema/input-lock.schema.json`, whose enum currently lists only `["held", "cloned", "fetched"]`. Resubmitting the pin job (`20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta`) once all six mirrors were full produced a clean lock (`28` entries, `0` problems, **J4**). Fixing `input-lock.schema.json` belongs to a product change outside setup.

## Waits for the user

Nothing blocks this brief. No unlisted fetch source was used or proposed, no replacement repository was needed, and no signature failed verification.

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

- I1: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/52cff5ff93e426ea57a3c642fd781807655ad01be4a062b4b92d9941deeb3bdb.json` (1 fetch run and 1 offline run(s), 35 test(s) executed). Lock entries: `revision:commons-io@cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0`, `revision:commons-io@e806e6b5926993ec6348a78542b1e1377a765e88`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i1-landed-tests-286be86d`: passed.
- I2: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/58095a19813963af3316ba90f2d12d0828cfb7b1aa2f7488aaa665c937ff69de.json` (1 fetch run and 1 offline run(s), 28 test(s) executed). Lock entries: `revision:commons-io@1af75d36371fb56603cccca8bfd8083f5c97d6f2`, `revision:commons-io@31cc5e824df9726d08cf5ee8154c1721abc2668d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i2-landed-tests-8b39a478`: passed.
- I3: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/8f003236ff2411113813180fa6a6b0b2be07ba4fc836b26f227905a1b32773ee.json` (1 fetch run and 1 offline run(s), 230 test(s) executed). Lock entries: `revision:jimfs@0e5725b4d44ec51d54fba15336aa23147c1bedc7`, `revision:jimfs@f0dcab50faa6626b9275d6604a89d7debfff3677`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i3-landed-tests-a30ba935`: passed.
- I4: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/255da4bf33d480e9e991c6adb1136aa0941865971b1b4174f76c9fcb96d69606.json` (1 fetch run and 1 offline run(s), 19 test(s) executed). Lock entries: `revision:commons-compress@a7a749f028a38a07c6b3765a4b2c3607b1ab6e71`, `revision:commons-compress@befbfe070270f61c29e032b51363dfc8c8ef51f1`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i4-landed-tests-851b3ba3`: passed.
- I4: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/47a515cc9182e7d4a17896e970a343bbc50b3896fdcabf65ad74c2cbfac5f949.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-io@e19519ad1a61ec6852601d28ffe94a8967e4e3e0`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i4-rebuilt-inputs-36bb232f`: passed.
- I5: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/45c35ca1e42dba7597e56f2ecbe06b842f2e2c7e6834a89ad9aaef070aeeeb27.json` (1 fetch run and 1 offline run(s), 18 test(s) executed). Lock entries: `revision:spring-boot@979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f`, `revision:spring-boot@a938beab5f1d370f63d62ce78f3ab029f868bd03`, `tool:gradle-9.9.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-224500-proof-03-stateful-io-i5-landed-tests-741386d3`: passed.
- I6: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/cba08a608b53e2cde72da84bba1cfc1d5cde8a5eb19dc5d83f29078edcbd96a2.json` (1 fetch run and 1 offline run(s), 52 test(s) executed). Lock entries: `revision:spring-framework@18860f5732ac4bccdd26bb4254f23ec57f4bd99c`, `revision:spring-framework@a38ebf4b7cffe5946e07d0fb8ef2d7dc0ec9bbe3`, `tool:gradle-9.8.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-224500-proof-03-stateful-io-i6-landed-tests-376fa34f`: passed.
- I7: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/a3ba1b155c3fb06db751474dfb596f73184994628caad50320ef12b29e45af83.json` (1 fetch run and 1 offline run(s), 108 test(s) executed). Lock entries: `revision:avro@3ea027ac26b41edc0f08fd8c042ee918c523bdac`, `revision:avro@4ec81bd0cdc8615e833582f257684cb61c892578`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224500-proof-03-stateful-io-i7-landed-tests-13b0a6ca`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `I1` | `landed-tests` | `tests-run` | 35 | `fails` (3 failing / 19) | yes |
| `I2` | `landed-tests` | `tests-run` | 28 | `fails` (16 failing / 28) | yes |
| `I3` | `landed-tests` | `tests-run` | 230 | `fails` (1 failing / 116) | yes |
| `I4` | `landed-tests` | `tests-run` | 19 | `fails` (1 failing / 10) | yes |
| `I4` | `rebuilt-inputs` | `builds` | — | — | — |
| `I5` | `landed-tests` | `tests-run` | 18 | `fails` (2 failing / 10) | yes |
| `I6` | `landed-tests` | `tests-run` | 52 | `fails` (1 failing / 27) | yes |
| `I7` | `landed-tests` | `tests-run` | 108 | `does-not-build` | no |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. I3: Run Google Jimfs #435 Maven build on JDK 21 (template jdk=21) while preserving the POM's 1.8 source/target. By setup agent (proof-03-stateful-io): google/jimfs has no repository profile yet and its POM sets java.version=1.8, causing auto-detection to pick JDK 8, whereas pom.xml declares error_prone_core 2.41.0 and maven-bundle-plugin 6.0.0 (jdk17-plus profile) and CI runs on JDK 21 (as did Example 550).
- J2. I4: Run Apache Commons Compress #725 and its rebuilt Commons IO 2.21.0-SNAPSHOT input on JDK 21, reconstructing commons-io:commons-io:2.21.0-SNAPSHOT from apache/commons-io master via case.rebuild. By setup agent (proof-03-stateful-io): Both Commons Compress pins declare commons-io:commons-io:2.21.0-SNAPSHOT, which is not served by public repositories or local mirrors; rebuilding via REBUILD_RULE at or before the fix commit preserves a common Commons IO dependency across both sides (as the brief requires), and JDK 21 matches all existing Apache Commons profiles including commons-io.
- J3. Configure all seven cases (I1-I7) with the landed-tests template at level tests-run and runtime=true. By setup agent (proof-03-stateful-io): The brief requires both original artifacts, JDK, ordered runtime classpaths, and working callers for all seven PRs; landed-tests with runtime=true verifies the landed regression tests and captures each changed module's sibling JARs and resolved runtime closure.
- J4. Resubmitted the pin job (20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta) after the first pin unshallowed three bare mirrors. By setup agent (proof-03-stateful-io): Pin job 20261223-224500-proof-03-stateful-io-pin-ec36943f legitimately unshallowed three shallow mirrors and emitted how='unshallowed' (jobs/setup.py:634), which jobs/schema/input-lock.schema.json rejects because its enum only lists held/cloned/fetched. Now that all six mirrors are full (shallow=false), re-running the pin job produces a valid lock without modifying jobs/.
- J5. I7: Retry I7 (Avro #2282) with -Dremoteresources.skip=true in template.set.mavenFlags (retry 1 of 2). By setup agent (proof-03-stateful-io): Initial resolution 0123a6c072d8 was withheld at fetch (digest-mismatch) on Maven Central's org.apache:apache-resource-bundles:2 POM (a known 2007 Maven Central .pom.sha1 mismatch pulled in only by maven-remote-resources-plugin under org.apache:apache:29). Skipping remote-resources omits only Apache boilerplate LICENSE/NOTICE generation while keeping all compilation, dependency verification, and tests intact.

**Not yet in a build profile:**

- I3: its own setting is in no build profile (jdk: 21). Propose the change to `jobs/profiles/google/jimfs.json` in `profile-proposal.json` with its reason, revisions and judgment.
- I4: its own setting is in no build profile (jdk: 21; inputRepositories: apache/commons-io). Propose the change to `jobs/profiles/apache/commons-compress.json` in `profile-proposal.json` with its reason, revisions and judgment.
- I7: its own setting is in no build profile (mavenFlags: -Dremoteresources.skip=true): Avro #2282 uses parent POM org.apache:apache:29, whose maven-remote-resources-plugin execution fetches org.apache:apache-jar-resource-bundle:1.4 and its parent org.apache:apache-resource-bundles:2, whose 2007 .pom.sha1 on Maven Central mismatches its .pom (digest-mismatch in receipt 0123a6c072d8). Skipping remote-resources omits only boilerplate LICENSE/NOTICE generation and leaves compilation, dependencies, and tests intact.. Propose the change to `jobs/profiles/apache/avro.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- I1 landed-tests: ready at `tests-run` by receipt `52cff5ff93e4`: the task ran through with no network on the base and the bundle the receipt names, and 35 test(s) executed.
- I1 landed-tests: landed tests transplanted onto the parent code failed (3 failing out of 19 test(s)): upstream test discrimination confirmed.
- I2 landed-tests: ready at `tests-run` by receipt `58095a198139`: the task ran through with no network on the base and the bundle the receipt names, and 28 test(s) executed.
- I2 landed-tests: landed tests transplanted onto the parent code failed (16 failing out of 28 test(s)): upstream test discrimination confirmed.
- I3 landed-tests: ready at `tests-run` by receipt `8f003236ff24`: the task ran through with no network on the base and the bundle the receipt names, and 230 test(s) executed.
- I3 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 116 test(s)): upstream test discrimination confirmed.
- I4 landed-tests: ready at `tests-run` by receipt `255da4bf33d4`: the task ran through with no network on the base and the bundle the receipt names, and 19 test(s) executed.
- I4 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 10 test(s)): upstream test discrimination confirmed.
- I4 rebuilt-inputs: ready at `builds` by receipt `47a515cc9182`: the task ran through with no network on the base and the bundle the receipt names.
- I4 rebuilt-inputs: its inputs were rebuilt (commons-io at e19519ad1a61, committed 2025-10-10T10:58:55+00:00) and kept as the tree 622d33228fbf (3 file(s)), which the case's other tasks read at their door.
- I5 landed-tests: ready at `tests-run` by receipt `45c35ca1e42d`: the task ran through with no network on the base and the bundle the receipt names, and 18 test(s) executed.
- I5 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 10 test(s)): upstream test discrimination confirmed.
- I5 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- I6 landed-tests: ready at `tests-run` by receipt `cba08a608b53`: the task ran through with no network on the base and the bundle the receipt names, and 52 test(s) executed.
- I6 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 27 test(s)): upstream test discrimination confirmed.
- I7 landed-tests: ready at `tests-run` by receipt `a3ba1b155c3f`: the task ran through with no network on the base and the bundle the receipt names, and 108 test(s) executed.
- I7 landed-tests: it is given a setting of its own by the request (`this-case`), beside what the repository's profile holds.
- revision `e806e6b5926993ec6348a78542b1e1377a765e88` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1af75d36371fb56603cccca8bfd8083f5c97d6f2` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `befbfe070270f61c29e032b51363dfc8c8ef51f1` of commons-compress: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a38ebf4b7cffe5946e07d0fb8ef2d7dc0ec9bbe3` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- I3: Run Google Jimfs #435 Maven build on JDK 21 (template jdk=21) while preserving the POM's 1.8 source/target. (setup agent (proof-03-stateful-io): google/jimfs has no repository profile yet and its POM sets java.version=1.8, causing auto-detection to pick JDK 8, whereas pom.xml declares error_prone_core 2.41.0 and maven-bundle-plugin 6.0.0 (jdk17-plus profile) and CI runs on JDK 21 (as did Example 550).)
- I4: Run Apache Commons Compress #725 and its rebuilt Commons IO 2.21.0-SNAPSHOT input on JDK 21, reconstructing commons-io:commons-io:2.21.0-SNAPSHOT from apache/commons-io master via case.rebuild. (setup agent (proof-03-stateful-io): Both Commons Compress pins declare commons-io:commons-io:2.21.0-SNAPSHOT, which is not served by public repositories or local mirrors; rebuilding via REBUILD_RULE at or before the fix commit preserves a common Commons IO dependency across both sides (as the brief requires), and JDK 21 matches all existing Apache Commons profiles including commons-io.)
- Configure all seven cases (I1-I7) with the landed-tests template at level tests-run and runtime=true. (setup agent (proof-03-stateful-io): The brief requires both original artifacts, JDK, ordered runtime classpaths, and working callers for all seven PRs; landed-tests with runtime=true verifies the landed regression tests and captures each changed module's sibling JARs and resolved runtime closure.)
- Resubmitted the pin job (20261223-224959-pin-the-inputs-of-the-setup-proof-03-sta) after the first pin unshallowed three bare mirrors. (setup agent (proof-03-stateful-io): Pin job 20261223-224500-proof-03-stateful-io-pin-ec36943f legitimately unshallowed three shallow mirrors and emitted how='unshallowed' (jobs/setup.py:634), which jobs/schema/input-lock.schema.json rejects because its enum only lists held/cloned/fetched. Now that all six mirrors are full (shallow=false), re-running the pin job produces a valid lock without modifying jobs/.)
- I7: Retry I7 (Avro #2282) with -Dremoteresources.skip=true in template.set.mavenFlags (retry 1 of 2). (setup agent (proof-03-stateful-io): Initial resolution 0123a6c072d8 was withheld at fetch (digest-mismatch) on Maven Central's org.apache:apache-resource-bundles:2 POM (a known 2007 Maven Central .pom.sha1 mismatch pulled in only by maven-remote-resources-plugin under org.apache:apache:29). Skipping remote-resources omits only Apache boilerplate LICENSE/NOTICE generation while keeping all compilation, dependency verification, and tests intact.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `I1` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `I2` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 0 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `I3` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | — | `jimfs` (9) | 1B+0E / 1B+0E |
| `I4` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (7) | 1B+0E / 1B+0E |
| `I5` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `buildpack/spring-boot-buildpack-platform` (19) | 1B+0E / 1B+0E |
| `I6` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | — | 1 / 1 JVMs | `spring-web` (106) | 7B+0E / 7B+0E |
| `I7` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | `this-case` | — | `lang/java/avro` (8) | 1B+0E / 1B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- I2 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- I4 landed-tests: an unreleased input is a reconstruction: commons-io at e19519ad1a61 (2.21.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 622d33228fbf. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- I5 landed-tests: resolved 29 timestamped -SNAPSHOT module(s) with up to +7.4 day(s) drift from the fix commit (latest 2026-11-20T08:04:57+00:00).
- I6 landed-tests: resolved 9 timestamped -SNAPSHOT module(s) with up to +26.4 day(s) drift from the fix commit (latest 2026-11-16T15:58:16+00:00).
- I7 landed-tests: landed tests transplanted onto the parent code did not build (buildExit=1): upstream test discrimination is not established by transplant alone.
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
