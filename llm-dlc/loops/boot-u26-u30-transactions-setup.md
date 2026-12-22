# Setup for boot-u26-u30-transactions

The setup agent (Claude Opus 5.6) set up [`boot-u26-u30-transactions.md`](boot-u26-u30-transactions.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-22. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u26-u30-transactions/`](../../verification/setups/boot-u26-u30-transactions/).

The case labels `U26`–`U30` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module | Landed tests | Boot version | Gradle | JDK |
|---|---|---|---|---|---|---|---|---|
| U26 | #52524 | `4f67ceb8` | `ada21161` | `module/spring-boot-kafka` | `KafkaAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U27 | #52592 | `979ccd4e` | `efc07db7` | `module/spring-boot-pulsar` | `PulsarAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.9.1 | 25.0.5 |
| U28 | #52562 | `5d159c7a` | `ab3e42a3` | `module/spring-boot-batch-data-mongodb` | `BatchDataMongoAutoConfigurationTests` | 4.1.3-SNAPSHOT | 9.8.1 | 25.0.5 |
| U29 | #52399 | `e63f2055` | `512a4f74` | `module/spring-boot-jdbc` | `DataSourceTransactionManagerAutoConfigurationTests` | 4.0.10-SNAPSHOT | 9.8.1 | 25.0.5 |
| U30 | #50432 | `42e725db` | `66b7a98e` | `module/spring-boot-kafka` | `KafkaAutoConfigurationTests` | 4.2.0-SNAPSHOT | 9.6.1 | 25.0.5 |

## What was asked

There is one request for the five cases
([`request.json`](../../verification/setups/boot-u26-u30-transactions/request.json)):

- **Revisions:** both sides of every pair, by full commit id. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` already held all ten.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping two runtime closures on each
  side: the changed module's, and `core/spring-boot-test`'s for `ApplicationContextRunner` and Mockito.
- **Toolchain:** `expand` read it from the
  [build profile](../../jobs/profiles/spring-projects/spring-boot.json) and each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories, all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`. It keeps the closure of the changed module and that of
  `core/spring-boot-test`, because the changed modules take the context runner and Mockito for their tests only.
- **J3:** `tests-run` is enough on all five cases, each at its first attempt. `jobs/classpath.py write` makes one
  class path per case from the changed module and `core/spring-boot-test`, and on it only the changed module's jar
  differs between parent and fix.
- **J4 (U27):** its pins declare SNAPSHOT dependencies. The Spring Framework jars on its class path are the
  2026-11-12 16:22 UTC build, six hours before the pins. Only Micrometer and Reactor Netty are newer than the pins
  there. Report these versions with the observations.
- **J5 (not to rely on):** the joined class path is not one the build ran. Outside U28 it holds two versions of a
  few libraries, such as commons-io. Name the changed module first so that its versions win.

What the landed tests say about the change, run on the parent's code:

| Case | Result on the parent | The test that fails there |
|---|---|---|
| U26 | 1 of 53 fails | `transactionManagerWithTransactionExecutionListenersIsConfigured` |
| U27 | 1 of 77 fails | `pulsarTransactionManagerWithTransactionExecutionListenersIsConfigured` |
| U28 | 1 of 14 fails | `mongoTransactionManagerWithTransactionExecutionListenersIsConfigured` |
| U29 | 1 of 10 fails | `transactionManagerWithPersistenceExceptionTranslationDisabled` |
| U30 | 1 of 54 fails | `streamsWithLeaveGroupOnClose` |

All five tell the fix from the parent. The brief's rows go further than these tests, so they rest on the domain
agent's own observations.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/boot-u26-u30-transactions/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- U26: landed-tests at `tests-run` (parent `4f67ceb843a890b56bf37cdcd0144729c1f553de`, fix `ada21161199a13bab8044c4898915f6f08af1ddc`), https://github.com/spring-projects/spring-boot/pull/52524
- U27: landed-tests at `tests-run` (parent `979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f`, fix `efc07db70d8b74118a0509f3dee6719133d34065`), https://github.com/spring-projects/spring-boot/pull/52592
- U28: landed-tests at `tests-run` (parent `5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153`, fix `ab3e42a3ea45fa3b8291325e181c980ac8aea789`), https://github.com/spring-projects/spring-boot/pull/52562
- U29: landed-tests at `tests-run` (parent `e63f2055a04f825b70778a12e1cf967a7882bfe8`, fix `512a4f742eda1891fcba1f2f7a900e9adb1b45aa`), https://github.com/spring-projects/spring-boot/pull/52399
- U30: landed-tests at `tests-run` (parent `42e725db10c06054db8960b587e891fea0add6ae`, fix `66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4`), https://github.com/spring-projects/spring-boot/pull/50432
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/boot-u26-u30-transactions/request.json`, asked by the setup agent of llm-dlc/loops/boot-u26-u30-transactions.md (Claude Opus 5.6), following the /run-setup skill's steps; the input lock is `verification/setups/boot-u26-u30-transactions/input-lock.json` (pinned, 15 entries).

### What is ready, at which level, by which receipt

- U26: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/cefac63ae2493c3e63604d5820025708f3cb816f1f1eb721c1dc275f10446eeb.json` (1 fetch run and 1 offline run(s), 105 test(s) executed). Lock entries: `revision:spring-boot@4f67ceb843a890b56bf37cdcd0144729c1f553de`, `revision:spring-boot@ada21161199a13bab8044c4898915f6f08af1ddc`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-030954-boot-u26-u30-transac-u26-landed-tests-cccd301e`: passed.
- U27: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/b97b2fbb2263cdda922cc4672c171142098a84dec7cfd7e058065bab0a799a36.json` (1 fetch run and 1 offline run(s), 149 test(s) executed). Lock entries: `revision:spring-boot@979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f`, `revision:spring-boot@efc07db70d8b74118a0509f3dee6719133d34065`, `tool:gradle-9.9.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-030954-boot-u26-u30-transac-u27-landed-tests-06ce4d47`: passed.
- U28: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ca5e62b5dc0d3b510e107c6c273748fbf426024574acc108419e338f7a61bab1.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-boot@5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153`, `revision:spring-boot@ab3e42a3ea45fa3b8291325e181c980ac8aea789`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-030954-boot-u26-u30-transac-u28-landed-tests-c56898ea`: passed.
- U29: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7fcf1438a24ce590bf01464582ef89c1f3ce80583fded56c51f18c38a9a2f923.json` (1 fetch run and 1 offline run(s), 20 test(s) executed). Lock entries: `revision:spring-boot@512a4f742eda1891fcba1f2f7a900e9adb1b45aa`, `revision:spring-boot@e63f2055a04f825b70778a12e1cf967a7882bfe8`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-030954-boot-u26-u30-transac-u29-landed-tests-1ced54a7`: passed.
- U30: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/7d9880359683064cfec57d9cef7ca2bbbe86fa4d7415f2c2181da02ba3db1cff.json` (1 fetch run and 1 offline run(s), 107 test(s) executed). Lock entries: `revision:spring-boot@42e725db10c06054db8960b587e891fea0add6ae`, `revision:spring-boot@66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4`, `tool:gradle-9.6.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261222-030954-boot-u26-u30-transac-u30-landed-tests-13c0b0e2`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `U26` | `landed-tests` | `tests-run` | 105 | `fails` (1 failing / 53) | yes |
| `U27` | `landed-tests` | `tests-run` | 149 | `fails` (1 failing / 77) | yes |
| `U28` | `landed-tests` | `tests-run` | 27 | `fails` (1 failing / 14) | yes |
| `U29` | `landed-tests` | `tests-run` | 20 | `fails` (1 failing / 10) | yes |
| `U30` | `landed-tests` | `tests-run` | 107 | `fails` (1 failing / 54) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels U26-U30 By setup agent of boot-u26-u30-transactions (Claude Opus 5.6): The brief is a durable-brief/v1 entry of kind pull-requests (lineage legacy-import, generate disabled), not a Proof Workflow brief. It has no .routing.json sibling, and its five decision digests appear in no JSON record under verification, briefs or llm-dlc/loops, only in the brief's own text. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares pins and tasks by case label, as the Boot U batches before this one did.
- J2. Every case uses the task template landed-tests at tests-run and keeps two runtime closures: the changed module's (module/spring-boot-kafka for U26 and U30, spring-boot-pulsar for U27, spring-boot-batch-data-mongodb for U28, spring-boot-jdbc for U29) and core/spring-boot-test's By setup agent of boot-u26-u30-transactions (Claude Opus 5.6): The brief's rows are caller observations through ApplicationContextRunner, with mocks for the client, factory, data source and connection. The changed modules take spring-boot-test as testImplementation only, so their own runtime scope lacks the runner and Mockito; spring-boot-test's scope at the same pin holds both (mockito-core and assertj-core are optional there, which this build keeps on the runtime class path). The modules' own build files give the rest: spring-boot-transaction, and as optional spring-boot-autoconfigure, kafka-streams (U30) and mongodb-driver-sync (U28).
- J3. tests-run is enough for setup on all five cases, and no further task is needed: each side's original jar and both runtime closures are kept, and on the class path made from them only the changed module's jar differs between parent and fix By setup agent of boot-u26-u30-transactions (Claude Opus 5.6): Each task built both pins and ran its landed tests offline with none failing, at the first attempt: U26 105, U27 149, U28 27, U29 20, U30 107. Transplanted onto the parent's code, exactly one landed test fails in each case, and it is the one for the change: transactionManagerWithTransactionExecutionListenersIsConfigured (U26), pulsarTransactionManagerWithTransactionExecutionListenersIsConfigured (U27), mongoTransactionManagerWithTransactionExecutionListenersIsConfigured (U28), transactionManagerWithPersistenceExceptionTranslationDisabled (U29), streamsWithLeaveGroupOnClose (U30). jobs/classpath.py writes one class path from the changed module and core/spring-boot-test for every case, with the same entries in the same order on both sides. It holds spring-boot-autoconfigure, spring-boot-transaction, spring-boot-test, Mockito and AssertJ, and per case spring-kafka and kafka-streams (U26, U30), spring-pulsar 2.0.8 (U27), spring-batch-core, spring-data-mongodb and mongodb-driver-sync (U28), and spring-jdbc 7.0.10 (U29), the versions the brief names where it names one. No source outside the machine's list was asked. The brief's rows go beyond the landed tests (order and its reversal, timeouts, the container factories, commit failure, repeated configuration), so those rest on the domain agent's own observations.
- J4. U27: U27 stays on the SNAPSHOT dependencies repo.spring.io served: Spring Framework 7.0.11-SNAPSHOT on its class path was built before both pins, and what is newer there is Micrometer and Reactor Netty By setup agent of boot-u26-u30-transactions (Claude Opus 5.6): Both pins declare SNAPSHOT versions, so no exact pinned upstream exists. The receipt lists 37 timestamped modules, up to 7.4 days after the fix (efc07db7, 2026-11-12T22:39Z). Of those, the kept class path holds nine Spring Framework jars (spring-tx, spring-context, spring-core, spring-beans, spring-test and others) at 7.0.11-20261112.162258-46, six hours before the parent (979ccd4e, 22:32Z), and reactor-core 3.8.9-20261110.081734-21. Only micrometer-commons and micrometer-observation 1.16.9-20261113.010950-9 and reactor-netty-core and -http 1.3.9-20261113.130042-44 postdate the pins. Spring Pulsar 2.0.8, which owns the manager and the container factory the claims read, is a release. Both sides resolve the same files, so the snapshots cannot make the difference between parent and fix. The domain agent should report these versions with its observations.
- J5. The class path made from the changed module and core/spring-boot-test is not one the build itself ran: outside U28 it holds two versions of a few libraries By setup agent of boot-u26-u30-transactions (Claude Opus 5.6): The two scopes were resolved separately, so a library can be there at both scopes' versions: commons-io 2.16.1 beside 2.20.0 (U26, U27, U29) or 2.21.0 (U30), and in U27 also guava, error_prone_annotations and j2objc-annotations. The entries of the module named first come first, so naming the changed module first lets its versions win, equally on both sides. No class the brief observes is in these libraries. Leaving an entry out is a declared exception (classpath.py --without, with a reason) and is the domain agent's to decide.

### What a domain agent may and may not rely on

**May rely on:**

- U26 landed-tests: ready at `tests-run` by receipt `cefac63ae249`: the task ran through with no network on the base and the bundle the receipt names, and 105 test(s) executed.
- U26 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 53 test(s)): upstream test discrimination confirmed.
- U26 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U27 landed-tests: ready at `tests-run` by receipt `b97b2fbb2263`: the task ran through with no network on the base and the bundle the receipt names, and 149 test(s) executed.
- U27 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 77 test(s)): upstream test discrimination confirmed.
- U27 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U28 landed-tests: ready at `tests-run` by receipt `ca5e62b5dc0d`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- U28 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 14 test(s)): upstream test discrimination confirmed.
- U28 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U29 landed-tests: ready at `tests-run` by receipt `7fcf1438a24c`: the task ran through with no network on the base and the bundle the receipt names, and 20 test(s) executed.
- U29 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 10 test(s)): upstream test discrimination confirmed.
- U29 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U30 landed-tests: ready at `tests-run` by receipt `7d9880359683`: the task ran through with no network on the base and the bundle the receipt names, and 107 test(s) executed.
- U30 landed-tests: landed tests transplanted onto the parent code failed (1 failing out of 54 test(s)): upstream test discrimination confirmed.
- U30 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- tests-run is enough for setup on all five cases, and no further task is needed: each side's original jar and both runtime closures are kept, and on the class path made from them only the changed module's jar differs between parent and fix (setup agent of boot-u26-u30-transactions (Claude Opus 5.6): Each task built both pins and ran its landed tests offline with none failing, at the first attempt: U26 105, U27 149, U28 27, U29 20, U30 107. Transplanted onto the parent's code, exactly one landed test fails in each case, and it is the one for the change: transactionManagerWithTransactionExecutionListenersIsConfigured (U26), pulsarTransactionManagerWithTransactionExecutionListenersIsConfigured (U27), mongoTransactionManagerWithTransactionExecutionListenersIsConfigured (U28), transactionManagerWithPersistenceExceptionTranslationDisabled (U29), streamsWithLeaveGroupOnClose (U30). jobs/classpath.py writes one class path from the changed module and core/spring-boot-test for every case, with the same entries in the same order on both sides. It holds spring-boot-autoconfigure, spring-boot-transaction, spring-boot-test, Mockito and AssertJ, and per case spring-kafka and kafka-streams (U26, U30), spring-pulsar 2.0.8 (U27), spring-batch-core, spring-data-mongodb and mongodb-driver-sync (U28), and spring-jdbc 7.0.10 (U29), the versions the brief names where it names one. No source outside the machine's list was asked. The brief's rows go beyond the landed tests (order and its reversal, timeouts, the container factories, commit failure, repeated configuration), so those rest on the domain agent's own observations.)
- U27: U27 stays on the SNAPSHOT dependencies repo.spring.io served: Spring Framework 7.0.11-SNAPSHOT on its class path was built before both pins, and what is newer there is Micrometer and Reactor Netty (setup agent of boot-u26-u30-transactions (Claude Opus 5.6): Both pins declare SNAPSHOT versions, so no exact pinned upstream exists. The receipt lists 37 timestamped modules, up to 7.4 days after the fix (efc07db7, 2026-11-12T22:39Z). Of those, the kept class path holds nine Spring Framework jars (spring-tx, spring-context, spring-core, spring-beans, spring-test and others) at 7.0.11-20261112.162258-46, six hours before the parent (979ccd4e, 22:32Z), and reactor-core 3.8.9-20261110.081734-21. Only micrometer-commons and micrometer-observation 1.16.9-20261113.010950-9 and reactor-netty-core and -http 1.3.9-20261113.130042-44 postdate the pins. Spring Pulsar 2.0.8, which owns the manager and the container factory the claims read, is a release. Both sides resolve the same files, so the snapshots cannot make the difference between parent and fix. The domain agent should report these versions with its observations.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `U26` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (107), `module/spring-boot-kafka` (45) | 9B+0E / 9B+0E |
| `U27` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (107), `module/spring-boot-pulsar` (55) | 8B+0E / 8B+0E |
| `U28` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (106), `module/spring-boot-batch-data-mongodb` (31) | 10B+0E / 10B+0E |
| `U29` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (107), `module/spring-boot-jdbc` (56) | 12B+0E / 12B+0E |
| `U30` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot-test` (106), `module/spring-boot-kafka` (46) | 9B+0E / 9B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- U27 landed-tests: resolved 37 timestamped -SNAPSHOT module(s) with up to +7.4 day(s) drift from the fix commit (latest 2026-11-20T08:04:57+00:00).
- revision `4f67ceb843a890b56bf37cdcd0144729c1f553de` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `ada21161199a13bab8044c4898915f6f08af1ddc` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `979ccd4e9ff5d5a34f2552ff5973a2254dcebc4f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `efc07db70d8b74118a0509f3dee6719133d34065` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `ab3e42a3ea45fa3b8291325e181c980ac8aea789` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e63f2055a04f825b70778a12e1cf967a7882bfe8` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `512a4f742eda1891fcba1f2f7a900e9adb1b45aa` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `42e725db10c06054db8960b587e891fea0add6ae` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `66b7a98edcdd83f50f5e4f14fa04ad09cf0b21a4` of spring-boot is pinned by its id alone: unsigned (no signature).
- The class path made from the changed module and core/spring-boot-test is not one the build itself ran: outside U28 it holds two versions of a few libraries (setup agent of boot-u26-u30-transactions (Claude Opus 5.6): The two scopes were resolved separately, so a library can be there at both scopes' versions: commons-io 2.16.1 beside 2.20.0 (U26, U27, U29) or 2.21.0 (U30), and in U27 also guava, error_prone_annotations and j2objc-annotations. The entries of the module named first come first, so naming the changed module first lets its versions win, equally on both sides. No class the brief observes is in these libraries. Leaving an entry out is a declared exception (classpath.py --without, with a reason) and is the domain agent's to decide.)
