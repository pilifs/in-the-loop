# Setup record of java-pr-project-depth-sources

## Setup record

Written by `jobs/setup.py record` from `verification/setups/java-pr-project-depth-sources/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- parquet-java-3870: source-runtime at `builds` (fix `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e`, parent `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d`), https://github.com/apache/parquet-java/pull/3870. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- jackson-databind-6048: source-runtime at `builds` (fix `f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625`, parent `93a315d523ce8e065595984bad86e9547658245a`), https://github.com/FasterXML/jackson-databind/pull/6048. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- parquet-java-3886: source-runtime at `builds` (fix `0902b0105b62fdc43d80abe3d3a059b0e8369010`, parent `89e01ee32ade7add1a7202e84772b3a831a9904b`), https://github.com/apache/parquet-java/pull/3886. Asked by Project depth Proof Workflow, for want of: The original schema stringifier calls BytesUtils.reverse(byte[]), absent from the support release. Compile BytesUtils and its source dependencies from the original parquet-common tree, together with the original schema package.
- parquet-java-3915: source-runtime at `builds` (fix `7b7840097ea5d26332d4290a07479d2c23c1ce54`, parent `e6079db9ab9cded591550b9d5953043b41872061`), https://github.com/apache/parquet-java/pull/3915. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- jackson-core-1695: source-runtime at `builds` (fix `05ad83b681e60f5724c1a72094065d28a2069f74`, parent `bed91e176ec56a132c08bf55e8377954fdd79670`), https://github.com/FasterXML/jackson-core/pull/1695. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- parquet-java-3950: source-runtime at `builds` (fix `14475eb186aff42b9f2154d86e74587c82d2f0f3`, parent `0902b0105b62fdc43d80abe3d3a059b0e8369010`), https://github.com/apache/parquet-java/pull/3950. Asked by Project depth Proof Workflow, for want of: The original schema stringifier calls BytesUtils.reverse(byte[]), absent from the support release. Compile BytesUtils and its source dependencies from the original parquet-common tree, together with the original schema package.
- jackson-core-1619: source-runtime at `builds` (fix `479765ba7abd52c283e81ed7a47aee0f09ba3032`, parent `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`), https://github.com/FasterXML/jackson-core/pull/1619. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- parquet-java-3867: source-runtime at `builds` (fix `1193f42ac4391705f142e4879f80c04c08f786c8`, parent `a415da956ff6c2ff072338dd1c683c95dc20d040`), https://github.com/apache/parquet-java/pull/3867. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- parquet-java-3805: source-runtime at `builds` (fix `b8cd05b7a83200b9412ca87bf94463a47e57b6bb`, parent `f045e39bcf7c5f36ee63b20c367b4b101f8734d4`), https://github.com/apache/parquet-java/pull/3805. Asked by Project depth Proof Workflow, for want of: Bind the exact source recipe, including a separate inventory of changed classes and all JAR members.
- Resolved from, in order: `file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`.
- The request is `verification/setups/java-pr-project-depth-sources/request.json`, asked by Project depth Proof Workflow; the input lock is `verification/setups/java-pr-project-depth-sources/input-lock.json` (pinned, 22 entries).

### What is ready, at which level, by which receipt

- parquet-java-3870: source-runtime at `builds`, by receipt `verification/readiness/receipts/ecb6d2d4cf004ec4093ae170d3fe791c8a796930920ed080e951a9096199bd23.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@567c0ec92533ef34f87b8bd9005f10e3c9fdc83d`, `revision:parquet-java@eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3870-so-80262080`: recorded-elsewhere.
- jackson-databind-6048: source-runtime at `builds`, by receipt `verification/readiness/receipts/b25d63d41586af2cc698b09e4ea009dbc073cf904d18a318c731c54df51163c6.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-databind@93a315d523ce8e065595984bad86e9547658245a`, `revision:jackson-databind@f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-jackson-databind-604-4dca412c`: recorded-elsewhere.
- parquet-java-3886: source-runtime at `builds`, by receipt `verification/readiness/receipts/72fc8bc4766e796c3af9b4c1e3eb428b4cbb937ec9c73aadfd94008680f27ea8.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@0902b0105b62fdc43d80abe3d3a059b0e8369010`, `revision:parquet-java@89e01ee32ade7add1a7202e84772b3a831a9904b`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3886-so-2e649538`: recorded-elsewhere.
- parquet-java-3915: source-runtime at `builds`, by receipt `verification/readiness/receipts/f1b15bde86f7c6b72251b936447978aebf2523e4d641f76a1a9124962ac29045.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@7b7840097ea5d26332d4290a07479d2c23c1ce54`, `revision:parquet-java@e6079db9ab9cded591550b9d5953043b41872061`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3915-so-a2060c30`: recorded-elsewhere.
- jackson-core-1695: source-runtime at `builds`, by receipt `verification/readiness/receipts/c7ab4c39f8faa4585c98ecdae1b06a7d43b07c61824ec989f7e9eea741c1dca0.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@05ad83b681e60f5724c1a72094065d28a2069f74`, `revision:jackson-core@bed91e176ec56a132c08bf55e8377954fdd79670`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-jackson-core-1695-so-d946f74d`: recorded-elsewhere.
- parquet-java-3950: source-runtime at `builds`, by receipt `verification/readiness/receipts/e2423441d91db163d372313ce44becf75e5a6fa2e72b3790366fc9caa91975e8.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@0902b0105b62fdc43d80abe3d3a059b0e8369010`, `revision:parquet-java@14475eb186aff42b9f2154d86e74587c82d2f0f3`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3950-so-b83b9cbc`: recorded-elsewhere.
- jackson-core-1619: source-runtime at `builds`, by receipt `verification/readiness/receipts/48dfc55d4f03bec2ce3392bea997f5a79e4094552ae641e8d52c46d76980b263.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:jackson-core@0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca`, `revision:jackson-core@479765ba7abd52c283e81ed7a47aee0f09ba3032`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-jackson-core-1619-so-988df263`: recorded-elsewhere.
- parquet-java-3867: source-runtime at `builds`, by receipt `verification/readiness/receipts/2f3c64e1571dabcc4544be2147114c18a42a6454f057a92a6d69dd858d343e8e.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@1193f42ac4391705f142e4879f80c04c08f786c8`, `revision:parquet-java@a415da956ff6c2ff072338dd1c683c95dc20d040`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3867-so-6fe071b4`: recorded-elsewhere.
- parquet-java-3805: source-runtime at `builds`, by receipt `verification/readiness/receipts/b649734754b232d64f60cbc6411a7e5ee0e5ebc5db265d92b42e1da97e7e6fd3.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:parquet-java@b8cd05b7a83200b9412ca87bf94463a47e57b6bb`, `revision:parquet-java@f045e39bcf7c5f36ee63b20c367b4b101f8734d4`, `tool:jdk-21`, `tool:maven-3.10.0`. Job `20261201-144000-java-pr-project-dept-parquet-java-3805-so-58340ace`: recorded-elsewhere.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. Parquet #3870 uses the JDK-only dependency closure of its two pinned source trees. Jackson Core #1619 and #1695 compile every non-modular Java unit and resource, generate PackageVersion from the original template and POM, and use the FastDoubleParser version named by both pins. By Project depth Proof Workflow: These public entries can run their actual project code without an unmatched released copy of their own library. Preserve the original Maven or Thrift setup stop separately.
- J2. The remaining six comparisons keep the original distribution question open. Databind #6048 builds all original Java on the archived release versions of its siblings. The five Parquet projections compile original changed sources on explicit released-support classpaths. By Project depth Proof Workflow: The original sibling snapshot or generated Thrift build was unavailable. Each separately registered projection includes the admitted rendering of those dependencies and the first stopped operation.

### What a domain agent may and may not rely on

**May rely on:**

- parquet-java-3870 source-runtime: ready at `builds` by receipt `ecb6d2d4cf00`: the task ran through with no network on the base and the bundle the receipt names.
- jackson-databind-6048 source-runtime: ready at `builds` by receipt `b25d63d41586`: the task ran through with no network on the base and the bundle the receipt names.
- parquet-java-3886 source-runtime: ready at `builds` by receipt `72fc8bc4766e`: the task ran through with no network on the base and the bundle the receipt names.
- parquet-java-3915 source-runtime: ready at `builds` by receipt `f1b15bde86f7`: the task ran through with no network on the base and the bundle the receipt names.
- jackson-core-1695 source-runtime: ready at `builds` by receipt `c7ab4c39f8fa`: the task ran through with no network on the base and the bundle the receipt names.
- parquet-java-3950 source-runtime: ready at `builds` by receipt `e2423441d91d`: the task ran through with no network on the base and the bundle the receipt names.
- jackson-core-1619 source-runtime: ready at `builds` by receipt `48dfc55d4f03`: the task ran through with no network on the base and the bundle the receipt names.
- parquet-java-3867 source-runtime: ready at `builds` by receipt `2f3c64e1571d`: the task ran through with no network on the base and the bundle the receipt names.
- parquet-java-3805 source-runtime: ready at `builds` by receipt `b649734754b2`: the task ran through with no network on the base and the bundle the receipt names.
- revision `eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `567c0ec92533ef34f87b8bd9005f10e3c9fdc83d` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0902b0105b62fdc43d80abe3d3a059b0e8369010` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `89e01ee32ade7add1a7202e84772b3a831a9904b` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7b7840097ea5d26332d4290a07479d2c23c1ce54` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e6079db9ab9cded591550b9d5953043b41872061` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `14475eb186aff42b9f2154d86e74587c82d2f0f3` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `1193f42ac4391705f142e4879f80c04c08f786c8` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `a415da956ff6c2ff072338dd1c683c95dc20d040` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `b8cd05b7a83200b9412ca87bf94463a47e57b6bb` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f045e39bcf7c5f36ee63b20c367b4b101f8734d4` of parquet-java: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `93a315d523ce8e065595984bad86e9547658245a` of jackson-databind: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `05ad83b681e60f5724c1a72094065d28a2069f74` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `479765ba7abd52c283e81ed7a47aee0f09ba3032` of jackson-core: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Parquet #3870 uses the JDK-only dependency closure of its two pinned source trees. Jackson Core #1619 and #1695 compile every non-modular Java unit and resource, generate PackageVersion from the original template and POM, and use the FastDoubleParser version named by both pins. (Project depth Proof Workflow: These public entries can run their actual project code without an unmatched released copy of their own library. Preserve the original Maven or Thrift setup stop separately.)

**May not rely on:**

- revision `bed91e176ec56a132c08bf55e8377954fdd79670` of jackson-core is pinned by its id alone: its signature is missing.
- revision `0d6c4707e4e9b3c24675af93ebc2ef1d0dbcc1ca` of jackson-core is pinned by its id alone: its signature is missing.
- The remaining six comparisons keep the original distribution question open. Databind #6048 builds all original Java on the archived release versions of its siblings. The five Parquet projections compile original changed sources on explicit released-support classpaths. (Project depth Proof Workflow: The original sibling snapshot or generated Thrift build was unavailable. Each separately registered projection includes the admitted rendering of those dependencies and the first stopped operation.)
