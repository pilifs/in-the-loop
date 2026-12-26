# Setup record of proof-03-transfer

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-03-transfer/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- T1: landed-tests at `tests-run` (parent `841736875c179084964a688753c3857003e709a1`, fix `8b35938f980905e35a0f5274d0afaf5f2d5e2bd9`), https://github.com/apache/commons-io/pull/932
- T2: landed-tests at `tests-run` (parent `16bcc65a493123dfc1eeba7b3943a69acf03e47c`, fix `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`), https://github.com/apache/commons-io/pull/879
- T3: landed-tests at `tests-run` (parent `b35bb9a9a4079fde3eafd9f87965c759e9de6bc8`, fix `c2114db0c6abc7a6454787653291d3576317a265`), https://github.com/apache/commons-io/pull/905
- T4: landed-tests at `tests-run` (parent `274cd956de35dc664a2caca200c2d73b2b37efdc`, fix `774079888218e1c4e433699a9391a6abaa74bb2d`), https://github.com/apache/commons-io/pull/868
- T6: landed-tests at `tests-run` (parent `d8e12423b47109c76196bbae454726a114cf7c07`, fix `871f7457b9373c8668a2324f4d662b18e74d63d3`), https://github.com/apache/commons-csv/pull/613
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://central.sonatype.com/repository/maven-snapshots/`.
- The request is `verification/setups/proof-03-transfer/request.json`, asked by the domain agent of briefs/accepted/proof-03-stateful-io.md, following the /run-setup skill; the input lock is `verification/setups/proof-03-transfer/input-lock.json` (pinned, 14 entries).

### What is ready, at which level, by which receipt

- T1: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/1b102f1c630598869d260fb41e27f2f57fc163bddd6b8099a552a3319b1422fc.json` (1 fetch run and 1 offline run(s), 34 test(s) executed). Lock entries: `revision:commons-io@841736875c179084964a688753c3857003e709a1`, `revision:commons-io@8b35938f980905e35a0f5274d0afaf5f2d5e2bd9`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261224-081200-proof-03-transfer-t1-landed-tests-7e75a3f3`: passed.
- T2: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/106145bdc823e6c538f4c2e8970b2ebb98de731dd32452d2cdd864d5caa72a32.json` (1 fetch run and 1 offline run(s), 115 test(s) executed). Lock entries: `revision:commons-io@16bcc65a493123dfc1eeba7b3943a69acf03e47c`, `revision:commons-io@4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261224-081200-proof-03-transfer-t2-landed-tests-8695f652`: passed.
- T3: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/55b93dc3aae240246c22c89f165c440e5c5d7d8c33cf6daaae32adb9e94db0ed.json` (1 fetch run and 1 offline run(s), 103 test(s) executed). Lock entries: `revision:commons-io@b35bb9a9a4079fde3eafd9f87965c759e9de6bc8`, `revision:commons-io@c2114db0c6abc7a6454787653291d3576317a265`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261224-081200-proof-03-transfer-t3-landed-tests-a2bee5a7`: passed.
- T4: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/76931398ce4639e29f435531d659ba7496dc62180f28b67c43e279a50530c3b1.json` (1 fetch run and 1 offline run(s), 94 test(s) executed). Lock entries: `revision:commons-io@274cd956de35dc664a2caca200c2d73b2b37efdc`, `revision:commons-io@774079888218e1c4e433699a9391a6abaa74bb2d`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261224-081200-proof-03-transfer-t4-landed-tests-d7244dde`: passed.
- T6: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/1c6227b50d7afc317d97aeaa7d4b8e226ac627117af883710606ad35d38f9eb3.json` (1 fetch run and 1 offline run(s), 326 test(s) executed). Lock entries: `revision:commons-csv@871f7457b9373c8668a2324f4d662b18e74d63d3`, `revision:commons-csv@d8e12423b47109c76196bbae454726a114cf7c07`, `tool:jdk-21.0.13-9-LTS`, `tool:maven-3.10.0`. Job `20261224-081200-proof-03-transfer-t6-landed-tests-14400c95`: passed.

| Case | Task | Level | Tests | Transplant (landed on parent) | Upstream discrimination |
|---|---|---|---|---|---|
| `T1` | `landed-tests` | `tests-run` | 34 | `fails` (6 failing / 23) | yes |
| `T2` | `landed-tests` | `tests-run` | 115 | `fails` (5 failing / 61) | yes |
| `T3` | `landed-tests` | `tests-run` | 103 | `fails` (7 failing / 56) | yes |
| `T4` | `landed-tests` | `tests-run` | 94 | `does-not-build` | no |
| `T6` | `landed-tests` | `tests-run` | 326 | `fails` (2 failing / 168) | yes |

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. T6: Build Commons CSV on JDK 21, as the profiles of the other Commons projects do. By the domain agent of proof-03-stateful-io: The pom compiles for Java 8 with --release, so the template would take a JDK 8. The project's own workflow builds on 8, 11, 17, 21, 25 and 26. Both pins built on 21.0.13 and 326 tests ran.

**Not yet in a build profile:**

- T6: its own setting is in no build profile (jdk: 21). Propose the change to `jobs/profiles/apache/commons-csv.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- T1 landed-tests: ready at `tests-run` by receipt `1b102f1c6305`: the task ran through with no network on the base and the bundle the receipt names, and 34 test(s) executed.
- T1 landed-tests: landed tests transplanted onto the parent code failed (6 failing out of 23 test(s)): upstream test discrimination confirmed.
- T2 landed-tests: ready at `tests-run` by receipt `106145bdc823`: the task ran through with no network on the base and the bundle the receipt names, and 115 test(s) executed.
- T2 landed-tests: landed tests transplanted onto the parent code failed (5 failing out of 61 test(s)): upstream test discrimination confirmed.
- T3 landed-tests: ready at `tests-run` by receipt `55b93dc3aae2`: the task ran through with no network on the base and the bundle the receipt names, and 103 test(s) executed.
- T3 landed-tests: landed tests transplanted onto the parent code failed (7 failing out of 56 test(s)): upstream test discrimination confirmed.
- T4 landed-tests: ready at `tests-run` by receipt `76931398ce46`: the task ran through with no network on the base and the bundle the receipt names, and 94 test(s) executed.
- T6 landed-tests: ready at `tests-run` by receipt `1c6227b50d7a`: the task ran through with no network on the base and the bundle the receipt names, and 326 test(s) executed.
- T6 landed-tests: landed tests transplanted onto the parent code failed (2 failing out of 168 test(s)): upstream test discrimination confirmed.
- revision `8b35938f980905e35a0f5274d0afaf5f2d5e2bd9` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `c2114db0c6abc7a6454787653291d3576317a265` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `774079888218e1c4e433699a9391a6abaa74bb2d` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `871f7457b9373c8668a2324f4d662b18e74d63d3` of commons-csv: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- T6: Build Commons CSV on JDK 21, as the profiles of the other Commons projects do. (the domain agent of proof-03-stateful-io: The pom compiles for Java 8 with --release, so the template would take a JDK 8. The project's own workflow builds on 8, 11, 17, 21, 25 and 26. Both pins built on 21.0.13 and 326 tests ran.)

| Case | Task | JDK (fix / parent) | Applied profile settings | Byte Buddy | Runtime closure | Binding (fix / parent) |
|---|---|---|---|---|---|---|
| `T1` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `T2` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `T3` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `T4` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (0) | 1B+0E / 1B+0E |
| `T6` | `landed-tests` | `21.0.13+9-LTS` / `21.0.13+9-LTS` | — | 1 / 1 JVMs | `.` (2) | 1B+0E / 1B+0E |

*Caller class paths for kept runtime closures are generated via `python3 jobs/classpath.py write RECEIPT --module MODULE`; full per-side records are preserved in `setup-record.json`.*

**May not rely on:**

- T4 landed-tests: landed tests transplanted onto the parent code did not build (buildExit=1): upstream test discrimination is not established by transplant alone.
- revision `841736875c179084964a688753c3857003e709a1` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `16bcc65a493123dfc1eeba7b3943a69acf03e47c` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `b35bb9a9a4079fde3eafd9f87965c759e9de6bc8` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `274cd956de35dc664a2caca200c2d73b2b37efdc` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- revision `d8e12423b47109c76196bbae454726a114cf7c07` of commons-csv is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
