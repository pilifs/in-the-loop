# Setup record of backlog-23-numbered

## Setup record

Written by `jobs/setup.py record` from `verification/setups/backlog-23-numbered/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- r03: numbered-inputs at `readable` (before `9b8decf99c9665f219cdd3a7c3fa9aaa61aec3ca`, after `e8de5a6d95ffb45cd532c2a863e6a726e159b7e3`)
- r04: numbered-inputs at `readable` (before `27bfcbbc823897169942ddc9a9ff9538486426c5`, after `db9a10bf3524923e8cd5be3f2b847002b8289f75`, release-after `b1280ffeaaa3d666606fbe92f34219303fa5bbd7`, release-before `83c6d100950221189d5d6001d3b2e806213f3a98`)
- g01: numbered-inputs at `readable` (before `e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, after `8cfc04e8719d00bde40b3faba19180cc92e20f9e`)
- g01: core-build at `builds` (before `e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, after `8cfc04e8719d00bde40b3faba19180cc92e20f9e`). Asked by proof-backlog-stages-2-3 domain, for want of: The isolated G01 attempt stopped before the checker at org.apache.commons:commons-parent:pom:105. Resolve both original JDK 11 Maven builds and their runtime classpaths via the repository door.
- s04: numbered-inputs at `readable` (fix `a1840bcc81f0fe2fb495856dded719125d869242`, parent `faa22ac0b26ec1af680ada5eabf94bdedf9c824f`)
- s05: numbered-inputs at `readable` (fix `c0a8a1edc69393e8141424037571d9825f5fc0f4`, parent `efae76a11d06cff9bd2a9d0865e0e4cfe554804d`)
- s06: numbered-inputs at `readable` (fix `cbf3c2ec706d16c56e6896b13ef0b5361be981c8`, parent `a3d44187dca3deb185455274bb877703f2f541fe`)
- s07: numbered-inputs at `readable` (fix `e806e6b5926993ec6348a78542b1e1377a765e88`, parent `cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0`)
- Resolved from, in order: `https://repo.maven.apache.org/maven2/`.
- Source `https://github.com/vigna/` was recorded by pin `20261215-094000-backlog-23-numbered-pin-181cb0e2` on 2026-12-15T09:48:45+00:00 (pinned). Current decision: no recorded human grant.
- The request is `verification/setups/backlog-23-numbered/request.json`, asked by proof-backlog-stages-2-3 domain; the input lock is `verification/setups/backlog-23-numbered/input-lock.json` (pinned, 28 entries).

### What is ready, at which level, by which receipt

- r03: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/1e5a2c1b249105f6f2631edabe6f94ba7682748073d77ab6ef5788d2735aae5a.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:spring-boot@9b8decf99c9665f219cdd3a7c3fa9aaa61aec3ca`, `revision:spring-boot@e8de5a6d95ffb45cd532c2a863e6a726e159b7e3`, `tool:jdk-21`, `tool:jdk-25`, `tool:jdk-8`. Job `20261215-094000-backlog-23-numbered-r03-numbered-inputs-dabbbf78`: passed.
- r04: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/1c1a72dd7907f39e3f6e941e489b7c40d02cd94a33f7bacaa1f4021947d8ad68.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:spring-framework@27bfcbbc823897169942ddc9a9ff9538486426c5`, `revision:spring-framework@83c6d100950221189d5d6001d3b2e806213f3a98`, `revision:spring-framework@b1280ffeaaa3d666606fbe92f34219303fa5bbd7`, `revision:spring-framework@db9a10bf3524923e8cd5be3f2b847002b8289f75`, `tool:jdk-21`, `tool:jdk-25`. Job `20261215-094000-backlog-23-numbered-r04-numbered-inputs-f538354d`: passed.
- g01: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/8c0a475677a59ba5980c9fdc42e8b6e9175d42662ef5724383258606e650b3dc.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:commons-numbers@8cfc04e8719d00bde40b3faba19180cc92e20f9e`, `revision:commons-numbers@e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, `tool:jdk-11`, `tool:jdk-21`, `tool:jdk-25`, `tool:maven`. Job `20261215-094000-backlog-23-numbered-g01-numbered-inputs-a7759b6b`: passed.
- g01: core-build at `builds`, by receipt `verification/readiness/receipts/42ac06bf21b4da268f4c910e26d27b2edd48437af451c57c890c6f28eb0a0b2e.json` (1 fetch run and 1 offline run(s)). Lock entries: `revision:commons-numbers@8cfc04e8719d00bde40b3faba19180cc92e20f9e`, `revision:commons-numbers@e7c172d2f4c7d171fed9060e77b5f91a20c36c91`, `tool:jdk-11`, `tool:jdk-21`, `tool:jdk-25`, `tool:maven`. Job `20261215-094000-backlog-23-numbered-g01-core-build-1839d37e`: passed.
- s04: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/2bddf06ef6f454abdb64c225eb72d9aa8558c2d2acd4f89c9eb76d51be2f3a64.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:fastutil@a1840bcc81f0fe2fb495856dded719125d869242`, `revision:fastutil@faa22ac0b26ec1af680ada5eabf94bdedf9c824f`, `tool:jdk-17`. Job `20261215-094000-backlog-23-numbered-s04-numbered-inputs-8facaa81`: passed.
- s05: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/f5f891a69a7ac1451840ea829c7f24f4ccecae9a79c2a446fdcd9b0050d5c0aa.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:guava@c0a8a1edc69393e8141424037571d9825f5fc0f4`, `revision:guava@efae76a11d06cff9bd2a9d0865e0e4cfe554804d`, `tool:jdk-17`. Job `20261215-094000-backlog-23-numbered-s05-numbered-inputs-b60f93e9`: passed.
- s06: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/141827f06059125f5e81736e76b0a182f7326a5403fa0f6334d279ab50b93045.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:fastutil@a3d44187dca3deb185455274bb877703f2f541fe`, `revision:fastutil@cbf3c2ec706d16c56e6896b13ef0b5361be981c8`, `tool:jdk-17`. Job `20261215-094000-backlog-23-numbered-s06-numbered-inputs-ed0f48b4`: passed.
- s07: numbered-inputs at `readable`, by receipt `verification/readiness/receipts/354c39cc9dc1938345b30144e0ec1088d5232c7aef783f2a2ba37f5d93ee491e.json` (0 fetch run and 1 offline run(s)). Lock entries: `revision:commons-io@cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0`, `revision:commons-io@e806e6b5926993ec6348a78542b1e1377a765e88`, `tool:jdk-17`. Job `20261215-094000-backlog-23-numbered-s07-numbered-inputs-2dccb751`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. Retain the successful pin 20261215-094000-backlog-23-numbered-pin-181cb0e2 as an unconsumable first attempt. Include the tag commit for Spring Core 5.3.6 as well as 5.3.7 in the linked second pin. By proof-backlog-stages-2-3 domain: The lock reader refused how=unshallowed for four mirrors. All four now have full history. R04 uses the release pair, and the first request named only the release-after commit with its mutation. Require both releases for correspondence.
- J2. Use seven readable operations for the pinned inputs and the separate G01 core-build receipt for both Maven builds. By proof-backlog-stages-2-3 domain: All seven input jobs passed. The original numbered G01 controls stopped before the checker at commons-parent 105. Resolution 42ac06bf21b4 then ran both original Maven commands on JDK 11 behind the closed repository door. The readable tasks alone supply no build or upstream test evidence. The S04 through S07 legacy fixtures remain bound by digest alone.

### What a domain agent may and may not rely on

**May rely on:**

- r03 numbered-inputs: ready at `readable` by receipt `1e5a2c1b2491`: the task ran through with no network on the base and the bundle the receipt names.
- r04 numbered-inputs: ready at `readable` by receipt `1c1a72dd7907`: the task ran through with no network on the base and the bundle the receipt names.
- g01 numbered-inputs: ready at `readable` by receipt `8c0a475677a5`: the task ran through with no network on the base and the bundle the receipt names.
- g01 core-build: ready at `builds` by receipt `42ac06bf21b4`: the task ran through with no network on the base and the bundle the receipt names.
- s04 numbered-inputs: ready at `readable` by receipt `2bddf06ef6f4`: the task ran through with no network on the base and the bundle the receipt names.
- s05 numbered-inputs: ready at `readable` by receipt `f5f891a69a7a`: the task ran through with no network on the base and the bundle the receipt names.
- s06 numbered-inputs: ready at `readable` by receipt `141827f06059`: the task ran through with no network on the base and the bundle the receipt names.
- s07 numbered-inputs: ready at `readable` by receipt `354c39cc9dc1`: the task ran through with no network on the base and the bundle the receipt names.
- revision `a1840bcc81f0fe2fb495856dded719125d869242` of fastutil: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cbf3c2ec706d16c56e6896b13ef0b5361be981c8` of fastutil: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `e806e6b5926993ec6348a78542b1e1377a765e88` of commons-io: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Use seven readable operations for the pinned inputs and the separate G01 core-build receipt for both Maven builds. (proof-backlog-stages-2-3 domain: All seven input jobs passed. The original numbered G01 controls stopped before the checker at commons-parent 105. Resolution 42ac06bf21b4 then ran both original Maven commands on JDK 11 behind the closed repository door. The readable tasks alone supply no build or upstream test evidence. The S04 through S07 legacy fixtures remain bound by digest alone.)

**May not rely on:**

- revision `9b8decf99c9665f219cdd3a7c3fa9aaa61aec3ca` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9b8decf99c9665f219cdd3a7c3fa9aaa61aec3ca` of spring-boot: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.5.4/apache-maven-3.5.4-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `e8de5a6d95ffb45cd532c2a863e6a726e159b7e3` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `e8de5a6d95ffb45cd532c2a863e6a726e159b7e3` of spring-boot: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.5.4/apache-maven-3.5.4-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `27bfcbbc823897169942ddc9a9ff9538486426c5` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `27bfcbbc823897169942ddc9a9ff9538486426c5` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.8.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `db9a10bf3524923e8cd5be3f2b847002b8289f75` of spring-framework is pinned by its id alone: signature not-checked (the signature is this content's and its key has expired: whether it counts is a person's to say).
- revision `db9a10bf3524923e8cd5be3f2b847002b8289f75` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.8.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `b1280ffeaaa3d666606fbe92f34219303fa5bbd7` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `b1280ffeaaa3d666606fbe92f34219303fa5bbd7` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.8.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `83c6d100950221189d5d6001d3b2e806213f3a98` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `83c6d100950221189d5d6001d3b2e806213f3a98` of spring-framework: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-6.8.3-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `e7c172d2f4c7d171fed9060e77b5f91a20c36c91` of commons-numbers is pinned by its id alone: unsigned (no signature).
- revision `8cfc04e8719d00bde40b3faba19180cc92e20f9e` of commons-numbers is pinned by its id alone: unsigned (no signature).
- revision `faa22ac0b26ec1af680ada5eabf94bdedf9c824f` of fastutil is pinned by its id alone: unsigned (no signature).
- revision `a3d44187dca3deb185455274bb877703f2f541fe` of fastutil is pinned by its id alone: unsigned (no signature).
- revision `c0a8a1edc69393e8141424037571d9825f5fc0f4` of guava is pinned by its id alone: unsigned (no signature).
- revision `c0a8a1edc69393e8141424037571d9825f5fc0f4` of guava: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `efae76a11d06cff9bd2a9d0865e0e4cfe554804d` of guava is pinned by its id alone: unsigned (no signature).
- revision `efae76a11d06cff9bd2a9d0865e0e4cfe554804d` of guava: its Maven wrapper names `https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.zip`, which the build pins and the lock does not: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `cfe19ad9dcc9d0c7308e2dc187b2f8b57de21af0` of commons-io is pinned by its id alone: signed, key not held: not checked (key `530AA5F25C25011F`).
- Retain the successful pin 20261215-094000-backlog-23-numbered-pin-181cb0e2 as an unconsumable first attempt. Include the tag commit for Spring Core 5.3.6 as well as 5.3.7 in the linked second pin. (proof-backlog-stages-2-3 domain: The lock reader refused how=unshallowed for four mirrors. All four now have full history. R04 uses the release pair, and the first request named only the release-after commit with its mutation. Require both releases for correspondence.)
