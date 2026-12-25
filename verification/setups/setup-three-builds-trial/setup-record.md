# Setup record of setup-three-builds-trial

## Setup record

Written by `jobs/setup.py record` from `verification/setups/setup-three-builds-trial/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- V03: landed-tests at `tests-run` (parent `e27cc0d10a1d2ae929429e8c0b690a74c4229078`, fix `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`), https://github.com/spring-projects/spring-boot/pull/53003
- V10: landed-tests at `tests-run` (parent `8fd61afa69e2559a86390f01aff2c17c45f21f52`, fix `a0d427d4b53e22dacc61b99efcdedc5243b19366`), https://github.com/spring-projects/spring-boot/pull/52871
- U33: landed-tests at `tests-run` (parent `328c65daeaeaa3e821bf0264433fa078325d9922`, fix `c66ea4136776e91022faf8f0e9e1ac3b1b71f474`), https://github.com/spring-projects/spring-boot/pull/50273
- U16: landed-tests at `tests-run` (parent `2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d`, fix `b75932f259ccabfa8d2c628e82c8f0ce854fb225`), https://github.com/spring-projects/spring-boot/pull/50779
- U18: landed-tests at `tests-run` (parent `8ae250cb6798ef6ebd18f71d14a10fd86a48080b`, fix `e0b90288665c06d4bead5624c61a32c2fa495895`), https://github.com/spring-projects/spring-boot/pull/52434
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/setup-three-builds-trial/request.json`, asked by LAB, for step 3 of the plan for the setup of briefs (2026-12-23); the input lock is `verification/setups/setup-three-builds-trial/input-lock.json` (pinned, 17 entries).

### What is ready, at which level, by which receipt

- V03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/268fd9819b3a11a3df4b374e50f098c07564a105e79782fe172673d66919705c.json` (1 fetch run and 1 offline run(s), 58 test(s) executed, 1 set aside for want of a network). Lock entries: `revision:spring-boot@aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`, `revision:spring-boot@e27cc0d10a1d2ae929429e8c0b690a74c4229078`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-233000-setup-three-builds-t-v03-landed-tests-b3885df6`: passed.
- V10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ea1d5edd9a842c610e7ad4ecb9eabec019733f0b4a8295554b965ac91b8b9112.json` (1 fetch run and 1 offline run(s), 184 test(s) executed). Lock entries: `revision:spring-boot@8fd61afa69e2559a86390f01aff2c17c45f21f52`, `revision:spring-boot@a0d427d4b53e22dacc61b99efcdedc5243b19366`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-233000-setup-three-builds-t-v10-landed-tests-ab8627c0`: passed.
- U33: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/29d026f31691e39b3350b57bef0126e448a3081c54c76a212d7cc68f97ecf228.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-boot@328c65daeaeaa3e821bf0264433fa078325d9922`, `revision:spring-boot@c66ea4136776e91022faf8f0e9e1ac3b1b71f474`, `tool:gradle-8.14.4`, `tool:jdk-17.0.21-9`. Job `20261223-233000-setup-three-builds-t-u33-landed-tests-8f925ebd`: passed.
- U16: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d23e379a2975517091432d3bec4fc1a3bc572e81bf795699e373f10c806af2f0.json` (2 fetch run and 2 offline run(s), 281 test(s) executed). Lock entries: `revision:spring-boot@2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d`, `revision:spring-boot@b75932f259ccabfa8d2c628e82c8f0ce854fb225`, `tool:gradle-9.6.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-233000-setup-three-builds-t-u16-landed-tests-7ac68282`: passed.
- U18: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/ef4ed2115b090ead3be8e8a286146dee41db31f3c1d6b31fca9df16da194f410.json` (2 fetch run and 2 offline run(s), 112 test(s) executed). Lock entries: `revision:spring-boot@8ae250cb6798ef6ebd18f71d14a10fd86a48080b`, `revision:spring-boot@e0b90288665c06d4bead5624c61a32c2fa495895`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261223-233000-setup-three-builds-t-u18-landed-tests-d95a3f47`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `V03` | `landed-tests` | `tests-run` | 58 | `fails` (4 failing / 30) | yes |
| `V10` | `landed-tests` | `tests-run` | 184 | `fails` (2 failing / 93) | yes |
| `U33` | `landed-tests` | `tests-run` | 27 | `fails` (3 failing / 15) | yes |
| `U16` | `landed-tests` | `tests-run` | 281 | `fails` (2 failing / 142) | yes |
| `U18` | `landed-tests` | `tests-run` | 112 | `fails` (2 failing / 57) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. at most two of the five cases were in the queue at the same time By LAB, at the user's word of 2026-12-24: Two proof briefs shared the machine, so elapsed times were taken under a load of up to 140 on 30 cores. Shares within one job compare; elapsed times of different jobs do not.
- J2. the shorter first run ("fetch": "resolve") is removed, and these five setups keep the receipts they earned with it By the user, 2026-12-25: It took 53 to 94 % of the time of the three offline builds, where a third was the limit, and missed files that the tests of U16 and U18 load while they run. The numbers are in trial-results.md.

### What a domain agent may and may not rely on

**May rely on:**

- V03 landed-tests: ready at `tests-run` by receipt `268fd9819b3a`: the task ran through with no network on the base and the bundle the receipt names, and 58 test(s) executed.
- V03 landed-tests: its job read back what the resolution built with no network and kept as the tree 700ba1c62bc2: 9 archive(s) of the fix and 9 of the parent, each as its inventory names it. Nothing was built a second time.
- V03 landed-tests: landed tests transplanted onto the parent code failed (4 failing out of 30 test(s)): upstream test discrimination confirmed.
- V03 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- V10 landed-tests: ready at `tests-run` by receipt `ea1d5edd9a84`: the task ran through with no network on the base and the bundle the receipt names, and 184 test(s) executed.
- V10 landed-tests: its job read back what the resolution built with no network and kept as the tree 1911018ad81d: 14 archive(s) of the fix and 14 of the parent, each as its inventory names it. Nothing was built a second time.
- V10 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 93 test(s)): upstream test discrimination confirmed.
- V10 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U33 landed-tests: ready at `tests-run` by receipt `29d026f31691`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- U33 landed-tests: its job read back what the resolution built with no network and kept as the tree b6373a72a1eb: 2 archive(s) of the fix and 2 of the parent, each as its inventory names it. Nothing was built a second time.
- U33 landed-tests: landed tests transplanted onto the parent code failed (3 failing out of 15 test(s)): upstream test discrimination confirmed.
- U33 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U16 landed-tests: ready at `tests-run` by receipt `d23e379a2975`: the task ran through with no network on the base and the bundle the receipt names, and 281 test(s) executed.
- U16 landed-tests: its job read back what the resolution built with no network and kept as the tree 19ba5db1f809: 1 archive(s) of the fix and 1 of the parent, each as its inventory names it. Nothing was built a second time.
- U16 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 142 test(s)): upstream test discrimination confirmed.
- U16 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- U18 landed-tests: ready at `tests-run` by receipt `ef4ed2115b09`: the task ran through with no network on the base and the bundle the receipt names, and 112 test(s) executed.
- U18 landed-tests: its job read back what the resolution built with no network and kept as the tree a8ae6d6495bf: 1 archive(s) of the fix and 1 of the parent, each as its inventory names it. Nothing was built a second time.
- U18 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 57 test(s)): upstream test discrimination confirmed.
- U18 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- the shorter first run ("fetch": "resolve") is removed, and these five setups keep the receipts they earned with it (the user, 2026-12-25: It took 53 to 94 % of the time of the three offline builds, where a third was the limit, and missed files that the tests of U16 and U18 load while they run. The numbers are in trial-results.md.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `V03` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-mongodb` (47) | — |
| `V10` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `module/spring-boot-webmvc` (40) | — |
| `U33` | `landed-tests` | `17.0.21+9` / `17.0.21+9` | `skip-buildsrc-tests` | 1 / 1 JVMs | `spring-boot-project/spring-boot-actuator` (205) | — |
| `U16` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | — |
| `U18` | `landed-tests` | `25.0.5+8-LTS` / `25.0.5+8-LTS` | `skip-buildsrc-tests` | 1 / 1 JVMs | `core/spring-boot` (33) | — |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- V03 landed-tests: 1 test(s) can't run without a network and were set aside at the fix and at the parent, so nothing is known of them: `org.springframework.boot.mongodb.autoconfigure.PropertiesMongoConnectionDetailsTests.protocolCanBeConfigured()` needs a network.
- U33 landed-tests: resolved 2 timestamped -SNAPSHOT module(s) with up to +28.3 day(s) drift from the fix commit (latest 2026-06-10T07:30:48+00:00).
- revision `e27cc0d10a1d2ae929429e8c0b690a74c4229078` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `8fd61afa69e2559a86390f01aff2c17c45f21f52` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a0d427d4b53e22dacc61b99efcdedc5243b19366` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `328c65daeaeaa3e821bf0264433fa078325d9922` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `c66ea4136776e91022faf8f0e9e1ac3b1b71f474` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `b75932f259ccabfa8d2c628e82c8f0ce854fb225` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `8ae250cb6798ef6ebd18f71d14a10fd86a48080b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e0b90288665c06d4bead5624c61a32c2fa495895` of spring-boot is pinned by its id alone: unsigned (no signature).
- at most two of the five cases were in the queue at the same time (LAB, at the user's word of 2026-12-24: Two proof briefs shared the machine, so elapsed times were taken under a load of up to 140 on 30 cores. Shares within one job compare; elapsed times of different jobs do not.)
