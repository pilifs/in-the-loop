# Setup for proof-01-arithmetic

The setup agent set up [`proof-01-arithmetic.md`](../../briefs/accepted/proof-01-arithmetic.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-23. It wrote no claims, examples, sidecars or
adapters, and it registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in [`verification/setups/proof-01-arithmetic/`](../../verification/setups/proof-01-arithmetic/).

The case labels `A1`–`A7` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module / Focus |
|---|---|---|---|---|
| A1 | `apache/commons-lang#1749` | `1a7ffb62400e` | `98dc24990bf9` | `BitField` (`org.apache.commons.lang3`) |
| A2 | `FasterXML/jackson-core#1203` | `f46b4d5bedf5` | `b2e382a73b48` | `NumberOutput` (`com.fasterxml.jackson.core.io`) |
| A3 | `apache/commons-lang#1865` | `ef7586831c78` | `355f246760ca` | `Fraction` (`org.apache.commons.lang3.math`) |
| A4 | `apache/avro#2520` | `119c3fc99203` | `abe6d421e82f` | `lang/java/avro` (`TimePeriod`, `Conversions`, `LogicalTypes`) |
| A5 | `ThreeTen/threeten-extra#433` | `9b5e316f5fad` | `cad4ef4bdf20` | `OffsetDate` (`org.threeten.extra`) |
| A6 | `apache/commons-lang#1718` | `034fea0a8d8b` | `3e50a7f9cf10` | `ArrayUtils` (`org.apache.commons.lang3`) |
| A7 | `apache/commons-numbers#223` | `e7c172d2f4c7` | `8cfc04e8719d` | `commons-numbers-core` (`ArithmeticUtils`) |

## What was asked

There is one request for all seven cases ([`request.json`](../../verification/setups/proof-01-arithmetic/request.json)):

- **Revisions:** both sides (`parent` and `fix`) of all seven pairs by full 40-character commit id, with the pull request named beside each case.
- **One task per case from the task template (`landed-tests`) with `runtime: true`:** builds original artifacts on both sides, executes the landed test classes (`tests-run`), records class inventories (`artifacts-fix.json`, `artifacts-parent.json`), and captures ordered runtime classpaths so the domain agent can build callers with `python3 jobs/classpath.py write RECEIPT --module MODULE`.
- **Toolchain:** Temurin JDK 21 (`jdk-21.0.13-9-LTS`) and Maven 3.10.0 (`maven-3.10.0`), Maven wrapper 3.9.3 (`maven-wrapper-3.9.3-e8ca76cf5a0cc087`) for `A2`, plus Temurin JDK 11 and JDK 17 for Avro's root POM toolchains (`A4`).
- **Where to resolve from**, in order: the S batch's local mirror (`file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`), Maven Central (`https://repo.maven.apache.org/maven2/`), and Sonatype Central snapshots (`https://central.sonatype.com/repository/maven-snapshots/`).
- **Keys:** the key folder retained on this machine (`~/.cache/in-the-loop/spring-java-data/keys`), which includes GitHub's `web-flow.gpg`, `apache-commons-KEYS`, and `allowed_signers`.

## What was decided

The four judgment calls (`J1`–`J4`) are recorded via `jobs/setup.py judge` and listed in `## Setup record` below. In short:

- **Uniform `landed-tests` + `runtime: true` across `A1`–`A7` (`J1`):** prepared all seven cases fresh at `tests-run` with `jobs/case_task.py` runtime closures rather than reusing legacy Dec 1 `case_task.sh` receipts (`A1`, `A6`) or the `builds`-only `core-build` receipt (`A7`).
- **Reconstructed 2.17 parent POMs for `A2` (`J2`, `J3`):** rebuilt expired snapshots `com.fasterxml.jackson:jackson-parent:2.17-rc1-SNAPSHOT` (`a4f60ee80d03`) and `com.fasterxml.jackson:jackson-bom`/`jackson-base:2.17.0-rc1-SNAPSHOT` (`18ba3c93470b`) via `rebuilt-inputs` (`d353a3d44d15`, tree `c4dd2b6a0065`); both sides of `A2` built against that reconstruction.
- **Skip `maven-remote-resources-plugin` on `A4` (`J4`):** passed `-Dremoteresources.skip=true` for Avro #2520 (`org.apache:apache:29`) to avoid Maven Central's mismatched 2007 `.sha1` on `org.apache:apache-resource-bundles:2` without disabling checksum verification or altering bytecode or tests.
- **Profile proposals:** proposed reusable updates for `apache/avro` and `fasterxml/jackson-core` in [`profile-proposal.json`](../../verification/setups/proof-01-arithmetic/profile-proposal.json), validated with `setup.py check`.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-01-arithmetic/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- A1: landed-tests at `tests-run` (parent `1a7ffb62400e6d7a666943de7f0c81d218ea7d0c`, fix `98dc24990bf93234cf63ed5c5dd43a4f07847baa`), https://github.com/apache/commons-lang/pull/1749
- A2: landed-tests at `tests-run` (parent `f46b4d5bedf50028bc97d1a9dbea0f2d2db9d366`, fix `b2e382a73b4825644569b52f74ab8631f4782e21`), https://github.com/FasterXML/jackson-core/pull/1203
- A2: rebuilt-inputs at `builds` (parent `f46b4d5bedf50028bc97d1a9dbea0f2d2db9d366`, fix `b2e382a73b4825644569b52f74ab8631f4782e21`), https://github.com/FasterXML/jackson-core/pull/1203
- A3: landed-tests at `tests-run` (parent `ef7586831c7842c97ad4be8693ddef6f94bb8b64`, fix `355f246760cad21ca597424b49bb1151c0a63a96`), https://github.com/apache/commons-lang/pull/1865
- A4: landed-tests at `tests-run` (parent `119c3fc99203cf6fb63dda7c3bb307c8841f179a`, fix `abe6d421e82fa1d7e2ff4ae19b8a73f2e75ca396`), https://github.com/apache/avro/pull/2520
- A5: landed-tests at `tests-run` (parent `9b5e316f5fad89ef80a05d8cdec522315c2e26ba`, fix `cad4ef4bdf209d8d76016e9d8322c18eab7c8cb0`), https://github.com/ThreeTen/threeten-extra/pull/433
- A6: landed-tests at `tests-run` (parent `034fea0a8d8b87cd3bacdf52334186d3ec74aa97`, fix `3e50a7f9cf103357d781483d41ec9c9386e69e9d`), https://github.com/apache/commons-lang/pull/1718
- A7: landed-tests at `tests-run` (parent `e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, fix `8cfc04e8719d00bde40b3faba19180cc92e20f9e`), https://github.com/apache/commons-numbers/pull/223
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/proof-01-arithmetic/request.json`, asked by the setup agent of briefs/accepted/proof-01-arithmetic.md, following the /run-setup skill; the input lock is `verification/setups/proof-01-arithmetic/input-lock.json` (pinned, 29 entries).

### What is ready, at which level, by which receipt

- A1: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/9dfdd154e00871b6d379a404d6537e106ca6c3a68580a2a0bc4c0879c2a722a0.json` (1 fetch run and 1 offline run(s), 35 test(s) executed). Lock entries: `revision:commons-lang@1a7ffb62400e6d7a666943de7f0c81d218ea7d0c`, `revision:commons-lang@98dc24990bf93234cf63ed5c5dd43a4f07847baa`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a1-landed-tests-ee69d3a5`: passed.
- A2: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/5f5fe17ab398171adb69cb0b88907cb9aec928ec4de01f63fae35a27ab0926ed.json` (1 fetch run and 1 offline run(s), 2 test(s) executed). Lock entries: `revision:jackson-core@b2e382a73b4825644569b52f74ab8631f4782e21`, `revision:jackson-core@f46b4d5bedf50028bc97d1a9dbea0f2d2db9d366`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:maven-wrapper-3.9.3-e8ca76cf5a0cc087`. Job `20261223-224200-proof-01-arithmetic-a2-landed-tests-d781107e`: passed.
- A2: rebuilt-inputs at `builds`, by receipt `verification/readiness/receipts/d353a3d44d15fa3373a39d04165d3b13d1b8e7f4bfd2ce23be299a8decb1c814.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-bom@18ba3c93470bb366d11272f814d0d569ac1dc078`, `revision:jackson-parent@a4f60ee80d038941e2bcdf108d615089b1440e61`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`, `tool:rebuild-maven-45a2e25688e7f069`. Job `20261223-224200-proof-01-arithmetic-a2-rebuilt-inputs-76dc1aaf`: passed.
- A3: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7b4b79db3bee09fc3a82aca73eb0213c1c745fd799dd6d93c234067e1496ec5a.json` (1 fetch run and 1 offline run(s), 97 test(s) executed). Lock entries: `revision:commons-lang@355f246760cad21ca597424b49bb1151c0a63a96`, `revision:commons-lang@ef7586831c7842c97ad4be8693ddef6f94bb8b64`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a3-landed-tests-b5e6665f`: passed.
- A4: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/3baeeda700f6d5e13176402cdc8515848530fa02e0268b90225970157b1b629e.json` (1 fetch run and 1 offline run(s), 89 test(s) executed). Lock entries: `revision:avro@119c3fc99203cf6fb63dda7c3bb307c8841f179a`, `revision:avro@abe6d421e82fa1d7e2ff4ae19b8a73f2e75ca396`, `tool:jdk-11.0.33-10`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a4-landed-tests-b119a25c`: passed.
- A5: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d9f27e6fa2ad5f5ded9deaf2b71c95d4e0ace897513e609898c00fb5985271f6.json` (1 fetch run and 1 offline run(s), 810 test(s) executed). Lock entries: `revision:threeten-extra@9b5e316f5fad89ef80a05d8cdec522315c2e26ba`, `revision:threeten-extra@cad4ef4bdf209d8d76016e9d8322c18eab7c8cb0`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a5-landed-tests-9d609ceb`: passed.
- A6: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/fa88a8bdb2887fd3e4466b8dd0396bc6cb4aedb9ab13c52fc4e65caf0177b4d0.json` (1 fetch run and 1 offline run(s), 716 test(s) executed). Lock entries: `revision:commons-lang@034fea0a8d8b87cd3bacdf52334186d3ec74aa97`, `revision:commons-lang@3e50a7f9cf103357d781483d41ec9c9386e69e9d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a6-landed-tests-be4b5b37`: passed.
- A7: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/56050f6e007c3dbb7c4adee7e2867df71ad6174c880d88e705679c436c513a34.json` (1 fetch run and 1 offline run(s), 57 test(s) executed). Lock entries: `revision:commons-numbers@8cfc04e8719d00bde40b3faba19180cc92e20f9e`, `revision:commons-numbers@e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261223-224200-proof-01-arithmetic-a7-landed-tests-c25e66bb`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `A1` | `landed-tests` | `tests-run` | 35 | `fails` (1 failing / 18) | yes |
| `A2` | `landed-tests` | `tests-run` | 2 | `does-not-build` | no |
| `A2` | `rebuilt-inputs` | `builds` | — | — | — |
| `A3` | `landed-tests` | `tests-run` | 97 | `fails` (10 failing / 58) | yes |
| `A4` | `landed-tests` | `tests-run` | 89 | `does-not-build` | no |
| `A5` | `landed-tests` | `tests-run` | 810 | `fails` (6 failing / 408) | yes |
| `A6` | `landed-tests` | `tests-run` | 716 | `fails` (2 failing / 360) | yes |
| `A7` | `landed-tests` | `tests-run` | 57 | `fails` (1 failing / 29) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. Prepare all seven cases (A1-A7) uniformly with the landed-tests task template and runtime=true at level tests-run, rather than reusing the earlier Dec 1 case_task.sh receipts for A1 (299cf11ec0c3) and A6 (d620cb9ff0ba) or the builds-only core-build receipt for A7 (42ac06bf21b4) By the setup agent of briefs/accepted/proof-01-arithmetic.md: The brief asks for original artifacts, JDK, ordered runtime classpaths, loaded class origins and a working caller per available side, and requires tests-run wherever a regression or reproduction must be seen to run. The Dec 1 java-pr-fast-follow receipts for A1 and A6 predate jobs/case_task.py runtime closure capture, and backlog-23-numbered's g01 core-build receipt for A7 skipped tests (-Dmaven.test.skip=true) at level builds. Preparing A1-A7 uniformly with landed-tests and runtime=true gives every case verified tests-run evidence, class inventories, and classpath.py-compatible runtime closures on pinned JDK 21 (plus JDK 11 and 17 toolchains for Avro A4).
- J2. A2: Rebuild A2's expired parent POM com.fasterxml.jackson:jackson-base:2.17.0-rc1-SNAPSHOT (and jackson-bom) from FasterXML/jackson-bom branch 2.17 via rebuilt-inputs before running A2 landed-tests By the setup agent of briefs/accepted/proof-01-arithmetic.md: Both A2 pins (f46b4d5bedf5 and b2e382a73b48, merged 2024-02-14) declare parent com.fasterxml.jackson:jackson-base:2.17.0-rc1-SNAPSHOT, an unreleased 2024 snapshot expired from Sonatype Central snapshots. Following /run-setup step 4, rebuild jackson-bom on branch 2.17 by REBUILD_RULE so A2's landed-tests builds from pinned sources rather than falling back.
- J3. A2: Prepend FasterXML/jackson-parent (branch 2.x, version 2.17-rc1-SNAPSHOT) before jackson-bom in A2.rebuild (retry 1 of 2) By the setup agent of briefs/accepted/proof-01-arithmetic.md: A2-rebuilt-inputs (readiness 0bd3e7ddd419) was withheld at fetch (absent) because jackson-bom 2.17.0-rc1-SNAPSHOT inherits expired snapshot com.fasterxml.jackson:jackson-parent:2.17-rc1-SNAPSHOT. Commit 600df76b9dd6 on jackson-parent branch 2.x (2024-02-09, before A2's fix 2024-02-14) states 2.17-rc1-SNAPSHOT and inherits released com.fasterxml:oss-parent:56.
- J4. A4: Pass -Dremoteresources.skip=true in A4's Maven build via template.set (retry 1 of 2) By the setup agent of briefs/accepted/proof-01-arithmetic.md: A4-landed-tests (readiness 18d1c9086a4a) was withheld at fetch (digest-mismatch) on org.apache:apache-resource-bundles:2 POM from Maven Central (a known mismatched 2007 .sha1 pulled only by maven-remote-resources-plugin in org.apache:apache:29 to package ASF LICENSE/NOTICE boilerplate). Skipping remote-resources keeps checksum verification intact and leaves all compiled Java classes and tests unchanged.

**Not yet in a build profile:**

- A2: its own setting is in no build profile (inputRepositories: fasterxml/jackson-parent; inputRepositories: fasterxml/jackson-bom). Propose the change to `jobs/profiles/fasterxml/jackson-core.json` in `profile-proposal.json` with its reason, revisions and judgment.
- A4: its own setting is in no build profile (mavenFlags: -Dremoteresources.skip=true): Avro #2520 inherits org.apache:apache:29, whose maven-remote-resources-plugin fetches org.apache:apache-jar-resource-bundle:1.4 -> org.apache:apache-resource-bundles:2, whose 2007 .sha1 on Maven Central mismatches its POM (withholding readiness 18d1c9086a4a at fetch as digest-mismatch). Skipping remote-resources omits only ASF LICENSE/NOTICE boilerplate in META-INF without altering compiled bytecode, tests, or checksum verification.. Propose the change to `jobs/profiles/apache/avro.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- A1 landed-tests: ready at `tests-run` by receipt `9dfdd154e008`: the task ran through with no network on the base and the bundle the receipt names, and 35 test(s) executed.
- A1 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 18 test(s)): upstream test discrimination confirmed.
- A2 landed-tests: ready at `tests-run` by receipt `5f5fe17ab398`: the task ran through with no network on the base and the bundle the receipt names, and 2 test(s) executed.
- A2 landed-tests: it starts from the build profile of fasterxml/jackson-core (package-version-template); each side's record says which of its settings applied to that tree.
- A2 rebuilt-inputs: ready at `builds` by receipt `d353a3d44d15`: the task ran through with no network on the base and the bundle the receipt names.
- A2 rebuilt-inputs: its inputs were rebuilt (jackson-parent at a4f60ee80d03, committed 2024-02-10T03:38:05+00:00, jackson-bom at 18ba3c93470b, committed 2024-02-10T01:25:44+00:00) and kept as the tree c4dd2b6a0065 (3 file(s)), which the case's other tasks read at their door.
- A3 landed-tests: ready at `tests-run` by receipt `7b4b79db3bee`: the task ran through with no network on the base and the bundle the receipt names, and 97 test(s) executed.
- A3 landed-tests: landed tests transplanted onto the parent code failed (10 failing out of 58 test(s)): upstream test discrimination confirmed.
- A4 landed-tests: ready at `tests-run` by receipt `3baeeda700f6`: the task ran through with no network on the base and the bundle the receipt names, and 89 test(s) executed.
- A4 landed-tests: it is given a setting of its own by the request (`this-case`), beside what the repository's profile holds.
- A5 landed-tests: ready at `tests-run` by receipt `d9f27e6fa2ad`: the task ran through with no network on the base and the bundle the receipt names, and 810 test(s) executed.
- A5 landed-tests: landed tests transplanted onto the parent code failed (6 failing out of 408 test(s)): upstream test discrimination confirmed.
- A6 landed-tests: ready at `tests-run` by receipt `fa88a8bdb288`: the task ran through with no network on the base and the bundle the receipt names, and 716 test(s) executed.
- A6 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 360 test(s)): upstream test discrimination confirmed.
- A7 landed-tests: ready at `tests-run` by receipt `56050f6e007c`: the task ran through with no network on the base and the bundle the receipt names, and 57 test(s) executed.
- A7 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 29 test(s)): upstream test discrimination confirmed.
- revision `98dc24990bf93234cf63ed5c5dd43a4f07847baa` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `355f246760cad21ca597424b49bb1151c0a63a96` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `3e50a7f9cf103357d781483d41ec9c9386e69e9d` of commons-lang: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b2e382a73b4825644569b52f74ab8631f4782e21` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `9b5e316f5fad89ef80a05d8cdec522315c2e26ba` of threeten-extra: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cad4ef4bdf209d8d76016e9d8322c18eab7c8cb0` of threeten-extra: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Prepare all seven cases (A1-A7) uniformly with the landed-tests task template and runtime=true at level tests-run, rather than reusing the earlier Dec 1 case_task.sh receipts for A1 (299cf11ec0c3) and A6 (d620cb9ff0ba) or the builds-only core-build receipt for A7 (42ac06bf21b4) (the setup agent of briefs/accepted/proof-01-arithmetic.md: The brief asks for original artifacts, JDK, ordered runtime classpaths, loaded class origins and a working caller per available side, and requires tests-run wherever a regression or reproduction must be seen to run. The Dec 1 java-pr-fast-follow receipts for A1 and A6 predate jobs/case_task.py runtime closure capture, and backlog-23-numbered's g01 core-build receipt for A7 skipped tests (-Dmaven.test.skip=true) at level builds. Preparing A1-A7 uniformly with landed-tests and runtime=true gives every case verified tests-run evidence, class inventories, and classpath.py-compatible runtime closures on pinned JDK 21 (plus JDK 11 and 17 toolchains for Avro A4).)
- A2: Rebuild A2's expired parent POM com.fasterxml.jackson:jackson-base:2.17.0-rc1-SNAPSHOT (and jackson-bom) from FasterXML/jackson-bom branch 2.17 via rebuilt-inputs before running A2 landed-tests (the setup agent of briefs/accepted/proof-01-arithmetic.md: Both A2 pins (f46b4d5bedf5 and b2e382a73b48, merged 2024-02-14) declare parent com.fasterxml.jackson:jackson-base:2.17.0-rc1-SNAPSHOT, an unreleased 2024 snapshot expired from Sonatype Central snapshots. Following /run-setup step 4, rebuild jackson-bom on branch 2.17 by REBUILD_RULE so A2's landed-tests builds from pinned sources rather than falling back.)
- A2: Prepend FasterXML/jackson-parent (branch 2.x, version 2.17-rc1-SNAPSHOT) before jackson-bom in A2.rebuild (retry 1 of 2) (the setup agent of briefs/accepted/proof-01-arithmetic.md: A2-rebuilt-inputs (readiness 0bd3e7ddd419) was withheld at fetch (absent) because jackson-bom 2.17.0-rc1-SNAPSHOT inherits expired snapshot com.fasterxml.jackson:jackson-parent:2.17-rc1-SNAPSHOT. Commit 600df76b9dd6 on jackson-parent branch 2.x (2024-02-09, before A2's fix 2024-02-14) states 2.17-rc1-SNAPSHOT and inherits released com.fasterxml:oss-parent:56.)
- A4: Pass -Dremoteresources.skip=true in A4's Maven build via template.set (retry 1 of 2) (the setup agent of briefs/accepted/proof-01-arithmetic.md: A4-landed-tests (readiness 18d1c9086a4a) was withheld at fetch (digest-mismatch) on org.apache:apache-resource-bundles:2 POM from Maven Central (a known mismatched 2007 .sha1 pulled only by maven-remote-resources-plugin in org.apache:apache:29 to package ASF LICENSE/NOTICE boilerplate). Skipping remote-resources keeps checksum verification intact and leaves all compiled Java classes and tests unchanged.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `A1` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (5) | 1B+0E / 1B+0E |
| `A2` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | `package-version-template` | — | `.` (1) | 1B+0E / 1B+0E |
| `A3` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `A4` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | `this-case` | — | `lang/java/avro` (8) | 1B+0E / 1B+0E |
| `A5` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | — | `.` (2) | 1B+0E / 1B+0E |
| `A6` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (5) | 1B+0E / 1B+0E |
| `A7` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | — | `commons-numbers-core` (0) | 1B+0E / 1B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- A2 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- A2 landed-tests: landed tests transplanted onto the parent code did not build (buildExit=1): upstream test discrimination is not established by transplant alone.
- A2 landed-tests: an unreleased input is a reconstruction: jackson-parent at a4f60ee80d03 (2.17-rc1-SNAPSHOT), jackson-bom at 18ba3c93470b (2.17.0-rc1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree c4dd2b6a0065. Both sides were built against that one tree. It is not what the project published under that version: a claim that depends on the exact bytes of those inputs rests on the reconstruction, and says so.
- A4 landed-tests: landed tests transplanted onto the parent code did not build (buildExit=1): upstream test discrimination is not established by transplant alone.
- revision `1a7ffb62400e6d7a666943de7f0c81d218ea7d0c` of commons-lang is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `ef7586831c7842c97ad4be8693ddef6f94bb8b64` of commons-lang is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `034fea0a8d8b87cd3bacdf52334186d3ec74aa97` of commons-lang is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `f46b4d5bedf50028bc97d1a9dbea0f2d2db9d366` of jackson-core is pinned by its id alone: unsigned (no signature).
- revision `119c3fc99203cf6fb63dda7c3bb307c8841f179a` of avro is pinned by its id alone: signature not-checked (the signature is this content's and its key has expired: whether it counts is a person's to say).
- revision `abe6d421e82fa1d7e2ff4ae19b8a73f2e75ca396` of avro is pinned by its id alone: signature not-checked (the signature is this content's and its key has expired: whether it counts is a person's to say).
- revision `e7c172d2f4c7d171fed9060e77b5f91a20c36c91` of commons-numbers is pinned by its id alone: unsigned (no signature).
- revision `8cfc04e8719d00bde40b3faba19180cc92e20f9e` of commons-numbers is pinned by its id alone: unsigned (no signature).
- revision `a4f60ee80d038941e2bcdf108d615089b1440e61` of jackson-parent is pinned by its id alone: unsigned (no signature).
- revision `18ba3c93470bb366d11272f814d0d569ac1dc078` of jackson-bom is pinned by its id alone: unsigned (no signature).
