# Setup for spring-03-boot

The setup agent (Claude Opus 5.5) set up [`spring-03-boot.md`](spring-03-boot.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-14. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that. The
request and the jobs' outputs are in [`verification/setups/spring-03-boot/`](../../verification/setups/spring-03-boot/).

The case labels `B01`–`B10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Runtime closure kept | Boot / Framework at both pins | Landed tests (changed test classes) |
|---|---|---|---|---|---|---|
| B01 | #52877 | `ebd9a509` | `fbf09296` | `core/spring-boot` | 4.0.11-SNAPSHOT / 7.0.11 | `BindableTests` |
| B02 | #52206 | `07fc2a63` | `54aa8e78` | `core/spring-boot` | 4.0.10-SNAPSHOT / **7.0.10-SNAPSHOT** | `ConfigurationPropertyNameTests` |
| B03 | #52989 | `0274313c` | `a5a20ef7` | `core/spring-boot` | 4.0.11-SNAPSHOT / 7.0.11 | none changed: the case names `OriginTrackedPropertiesLoaderTests` |
| B04 | #52657 | `574496a6` | `3b8d0143` | `core/spring-boot` | 4.0.10-SNAPSHOT / **7.0.11-SNAPSHOT** | `OriginTrackedPropertiesLoaderTests` |
| B05 | #52557 | `7c1bef5e` | `9ef5b48b` | `core/spring-boot` | 4.0.10-SNAPSHOT / 7.0.10 | `DurationStyleTests`, `DurationToNumberConverterTests` |
| B06 | #52528 | `26538599` | `a8113be3` | `core/spring-boot` | 4.0.10-SNAPSHOT / 7.0.10 | `AbstractJsonParserTests` (through its concrete subclasses) |
| B07 | #52205 | `42b18225` | `a9060ac5` | `core/spring-boot` | 4.0.9-SNAPSHOT / **7.0.10-SNAPSHOT** | `OriginTrackedResourceTests` |
| B08 | #52282 | `6e3602f4` | `aaca41eb` | `module/spring-boot-web-server` | 4.0.10-SNAPSHOT / **7.0.10-SNAPSHOT** | `MimeMappingsTests` |
| B09 | #52991 | `a5a20ef7` | `19fc0da6` | `module/spring-boot-actuator` | 4.0.11-SNAPSHOT / 7.0.11 | `InMemoryHttpExchangeRepositoryTests` |
| B10 | #52992 | `dde2debd` | `0274313c` | `core/spring-boot` | 4.0.11-SNAPSHOT / 7.0.11 | `StandardStackTracePrinterTests` |

Two revisions are shared between cases. B09's parent is B03's fix (`a5a20ef7`), and B03's parent is B10's fix
(`0274313c`). The ten cases have 18 distinct commits.

**EW-1.** The brief's shared loader fixture names Git blob `6d97623efcef7236afdda4c3de0dfd0d9e7f7256` for
`OriginTrackedPropertiesLoader.java` at B04's fix (`3b8d0143`) and at B03's parent (`0274313c`). The mirror gives that
blob at both revisions. Each pair is still built on its own, as the brief asks.

## What was asked

There is one request for the ten cases ([`request.json`](../../verification/setups/spring-03-boot/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held 3 of the 18 commits. The first pin job
  (`20261214-185432-spring-03-boot-pin-pin-58260fea`, `pinNetwork: fetch`) fetched the rest from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`.** Each task keeps the runtime closure of
  the module its brief caller uses: each side's original module, its sibling jars at the same pin, and the resolved
  runtime scope by digest. B03's landing changed only its test resource, so the case names the regression class that
  reads that resource.
- **Toolchain:** `expand` read it from the profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json)) and from
  each pin's wrapper. The build runs on Temurin 25.0.5+8 from `~/.sdkman/candidates/java/`. The Gradle versions are
  9.8.1 (B02, B05–B08), 9.9.1 (B04) and 9.9.2 (B01, B03, B09, B10), each pinned by the publisher's checksum that the
  S01–S50 setup kept. Every case has the profile's `skip-buildsrc-tests` setting, because `buildSrc/build.gradle`
  exists at every pin.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons:

- no routing index and no comparison registration, because the brief is a Brief Workflow entry with no routing
  record;
- which module's runtime closure each case keeps;
- `tests-run` for every case, with B03's named regression class;
- which signature keys were used;
- how the Framework snapshot dependencies of B02, B04, B07 and B08 are taken;
- not to propose B03's named test class for the build profile (J6). The record flags it as being in no profile,
  but a profile holds a test only as the `defaultTests` of every Spring Boot landing without a test class. Every
  other setting the ten tasks used is already in the profile, so this setup writes no `profile-proposal.json`.

## What came back

All ten tasks are ready at `tests-run`, and nothing was withheld. Each resolution passed after one fetch run and
one offline run. No receipt has a warning, and no source outside the allowed list was used. Each task job then
ran on the prepared inputs and passed. Each case's job built and tested both sides, then ran the fix's tests
against the parent's code (the transplant):

| Case | Tests at the fix | Parent's own tests | Transplant: failing tests on the parent's code |
|---|---:|---:|---|
| B01 | 28 | 27 | `withAnnotationsDoesNotForgetBindRestrictions` |
| B02 | 91 | 87 | `isValidWhenNotValidShouldReturnFalse`, `ofNameWhenMissingCloseBracketAtEndOfName`, `ofNameWhenOnlyMissingCloseBracket` |
| B03 | 45 | 45 | `compareToJavaProperties` |
| B04 | 45 | 43 | the two `loadWhenMultiDocumentWithTrailingWhitespace…` tests (following properties, and their location) |
| B05 | 46 | 33 | the `Long.MIN_VALUE` and `Long.MAX_VALUE` microsecond cases, and two conversion-service cases |
| B06 | 140 | 128 | `escapeControlCharacters`, `escapeMalformedUnicodeThrowsJsonParseException`, `escapeUnicode`, `escapeUnicodeInNestedMap` |
| B07 | 21 | 21 | `equalsAndHashCode` |
| B08 | 24 | 21 | `createFromDefault`, `equalsIsSymmetricWithDefault`, `makeUnmodifiableFromDefault` |
| B09 | 3 | 2 | `changingReverseReordersStoredExchangesAndEvictsOldestFirst` |
| B10 | 33 | 23 | 7: the exact-length and line-boundary truncation tests and the minimum-length checks |

The counts come from the jobs' step logs at the results head `558e916894fa`. No test failed at the fix, and none of
the parent's own tests failed at the parent. In every case the transplant fails only on the landing's own
regression tests, so each regression was shown to run.

The Framework snapshots in J5 were still served, as timestamped builds. B02, B07 and B08 resolved
`7.0.10-20261016.104357-125`, and B04 resolved `7.0.11-20261112.162258-46`. Each is recorded by digest in its
receipt, and both sides of a case share it. These may not be the exact builds the pins were tested against. A claim
that could depend on Spring Core or another Framework jar should say which build ran. No fallback was needed.

A caller's class path comes from a case's receipt: `python3 jobs/classpath.py write RECEIPT --module MODULE`. B08's
closure also holds the `spring-boot` jar of its own pin, beside `spring-boot-autoconfigure` and `spring-boot-test`.
B09's holds the `spring-boot` and `spring-boot-web-server` jars of its own pin.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-03-boot/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- B01: landed-tests at `tests-run` (parent `ebd9a5094ee3286558fb30585daeb71fe1faa707`, fix `fbf092964d437bb92ffa7b75c3c6c0f405c8b666`), https://github.com/spring-projects/spring-boot/pull/52877
- B02: landed-tests at `tests-run` (parent `07fc2a630ee9da4fa518f15d62b03d87a37588bc`, fix `54aa8e789e001ea43307d9ceb09eeb6f2031f2c4`), https://github.com/spring-projects/spring-boot/pull/52206
- B03: landed-tests at `tests-run` (parent `0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b`, fix `a5a20ef7269b31a92eac23ff946ac61460006bb1`), https://github.com/spring-projects/spring-boot/pull/52989
- B04: landed-tests at `tests-run` (parent `574496a65b73da4589fee7e42929e213fb85d4f9`, fix `3b8d0143a891e4d4cd04ae1c6c507155fbb33c08`), https://github.com/spring-projects/spring-boot/pull/52657
- B05: landed-tests at `tests-run` (parent `7c1bef5e4d7d74642eca5defe24beec37f57810f`, fix `9ef5b48b9a077778763fc95224136c3aec843144`), https://github.com/spring-projects/spring-boot/pull/52557
- B06: landed-tests at `tests-run` (parent `26538599508a0a95c00c41298f8f2356a5a0436b`, fix `a8113be3b9b1263fbebafcf50c6c17d9341c68e6`), https://github.com/spring-projects/spring-boot/pull/52528
- B07: landed-tests at `tests-run` (parent `42b182259cc6d4f9ed67bb2f387fed7e6b2c4979`, fix `a9060ac592051d4fc91a164af81a79696d29f087`), https://github.com/spring-projects/spring-boot/pull/52205
- B08: landed-tests at `tests-run` (parent `6e3602f4a3d208d15e48e250d28653c85d324d76`, fix `aaca41eb4262b0570d610d97e30857fb3cb17089`), https://github.com/spring-projects/spring-boot/pull/52282
- B09: landed-tests at `tests-run` (parent `a5a20ef7269b31a92eac23ff946ac61460006bb1`, fix `19fc0da6f84960233224b687af77b8e6fc2c49cd`), https://github.com/spring-projects/spring-boot/pull/52991
- B10: landed-tests at `tests-run` (parent `dde2debdb0985a0e62e174c9c949cd356c2f8e24`, fix `0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b`), https://github.com/spring-projects/spring-boot/pull/52992
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/spring-03-boot/request.json`, asked by the setup agent of llm-dlc/loops/spring-03-boot.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-03-boot/input-lock.json` (pinned, 23 entries).

### What is ready, at which level, by which receipt

- B01: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/1d7943eecd557068c916a3c551fc7d407c4ca002fbca6a8f2ec0856796e15be0.json` (1 fetch run and 1 offline run(s), 55 test(s) executed). Lock entries: `revision:spring-boot@ebd9a5094ee3286558fb30585daeb71fe1faa707`, `revision:spring-boot@fbf092964d437bb92ffa7b75c3c6c0f405c8b666`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b01-landed-tests-d789e5de`: passed.
- B02: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/808709f4e16d9695994da157422d93281731110f962d8e4072a452dc0b49e14a.json` (1 fetch run and 1 offline run(s), 178 test(s) executed). Lock entries: `revision:spring-boot@07fc2a630ee9da4fa518f15d62b03d87a37588bc`, `revision:spring-boot@54aa8e789e001ea43307d9ceb09eeb6f2031f2c4`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b02-landed-tests-d99026ba`: passed.
- B03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/6a70dae28ada1cbc3badfe26c7ffce998d6be349db7cc2081cfafc8620486064.json` (1 fetch run and 1 offline run(s), 90 test(s) executed). Lock entries: `revision:spring-boot@0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b`, `revision:spring-boot@a5a20ef7269b31a92eac23ff946ac61460006bb1`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b03-landed-tests-12c7a201`: passed.
- B04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/d02286eeae612b38b215ce957532abcf5675ba48fb006048d31b43d85b0a18b3.json` (1 fetch run and 1 offline run(s), 88 test(s) executed). Lock entries: `revision:spring-boot@3b8d0143a891e4d4cd04ae1c6c507155fbb33c08`, `revision:spring-boot@574496a65b73da4589fee7e42929e213fb85d4f9`, `tool:gradle-9.9.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b04-landed-tests-e708fc90`: passed.
- B05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c13361ade4c079c3515623536771b4d6812cd9b3515a6476883536df972ab494.json` (1 fetch run and 1 offline run(s), 79 test(s) executed). Lock entries: `revision:spring-boot@7c1bef5e4d7d74642eca5defe24beec37f57810f`, `revision:spring-boot@9ef5b48b9a077778763fc95224136c3aec843144`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b05-landed-tests-810e328b`: passed.
- B06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/8be75261e07ec2af516eb5f3ba9b44cf0cdc1d4dd31e1be8c1401c32a682507e.json` (1 fetch run and 1 offline run(s), 268 test(s) executed). Lock entries: `revision:spring-boot@26538599508a0a95c00c41298f8f2356a5a0436b`, `revision:spring-boot@a8113be3b9b1263fbebafcf50c6c17d9341c68e6`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b06-landed-tests-faf96ffb`: passed.
- B07: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/41fb4c3629883940500eef59bffa2567775ee9ac636e0f6358444dd2724ebf8d.json` (1 fetch run and 1 offline run(s), 42 test(s) executed). Lock entries: `revision:spring-boot@42b182259cc6d4f9ed67bb2f387fed7e6b2c4979`, `revision:spring-boot@a9060ac592051d4fc91a164af81a79696d29f087`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b07-landed-tests-c8aaa397`: passed.
- B08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/64cfc83f05bc0f2a184443b56966c33d0e6c5bb259bb9735201128995be29686.json` (1 fetch run and 1 offline run(s), 45 test(s) executed). Lock entries: `revision:spring-boot@6e3602f4a3d208d15e48e250d28653c85d324d76`, `revision:spring-boot@aaca41eb4262b0570d610d97e30857fb3cb17089`, `tool:gradle-9.8.1`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b08-landed-tests-d3944aa9`: passed.
- B09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/49669d7ee97cc4368dcd8a152fbe5619d163059001d9da831b8c53d164ed487f.json` (1 fetch run and 1 offline run(s), 5 test(s) executed). Lock entries: `revision:spring-boot@19fc0da6f84960233224b687af77b8e6fc2c49cd`, `revision:spring-boot@a5a20ef7269b31a92eac23ff946ac61460006bb1`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b09-landed-tests-52a7da35`: passed.
- B10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/0ce301d8dcd2ed379e0fad122b9ebd8d3e0176599d5279929ce719f90661a840.json` (1 fetch run and 1 offline run(s), 56 test(s) executed). Lock entries: `revision:spring-boot@0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b`, `revision:spring-boot@dde2debdb0985a0e62e174c9c949cd356c2f8e24`, `tool:gradle-9.9.2`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-185432-spring-03-boot-b10-landed-tests-b1754d00`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan, and are set up by the brief's case labels B01-B10 By setup agent of spring-03-boot (Claude Opus 5.5): The brief is a Brief Workflow entry of kind pull-requests (queue journal 2026-12-14T06:07:32Z), identical to the run input f1af7e0d, not a Proof Workflow brief or an imported whole brief of a family: it has no .routing.json sibling, and no file in the repository holds its decision digests (subject-af0190bfc1b8 is a generic runtime subject that other briefs share). Its line about registering missing comparisons applies to an imported whole brief. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label, as spring-01-core and spring-02-web did.
- J2. Every case uses the task template with the runtime closure of the module its brief caller uses: core/spring-boot (B01-B07, B10), module/spring-boot-web-server (B08), module/spring-boot-actuator (B09) By setup agent of spring-03-boot (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller, the ordered classpath and artifact digests, and names the module of each case's build link, including the separate web server and actuator modules. Each caller needs only the changed module and its runtime scope (Spring Core, the binding and conversion dependencies, the packaged MIME table in the web-server jar, the actuator's exchange classes), which the closure keeps by coordinates and digest with sibling jars at the same pin. Read a caller's class path with python3 jobs/classpath.py write RECEIPT --module MODULE, never by hand.
- J3. B03: Every case asks for the level tests-run. B03's landing changed no test class, so its case names the regression class core/spring-boot:org.springframework.boot.env.OriginTrackedPropertiesLoaderTests By setup agent of spring-03-boot (Claude Opus 5.5): B03 (#52989) changed OriginTrackedPropertiesLoader.java and the test resource test-properties.properties only. The brief names the regression: the changed fixture feeds OriginTrackedPropertiesLoaderTests.compareToJavaProperties, the JDK Properties comparison. The test class is the same blob (cb24fc75) at both pins, so it runs on the landed code and on the parent's with the resource of each side. Each of the other nine landings changed a test class of its module, which the template runs at the fix and, where the parent holds it, at the parent.
- J4. Signatures are checked against the keys the S01-S50 Spring Boot setup retained; no key was looked up By setup agent of spring-03-boot (Claude Opus 5.5): ~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys is the folder a Spring Boot batch's setup retained (GitHub's web-flow key and two committers' keys). The pin job found all 18 distinct revisions unsigned, so each is pinned by its commit id alone; none failed to verify.
- J5. Dependencies at a -SNAPSHOT version are resolved as repo.spring.io/snapshot serves them now, and recorded by digest. B02, B07 and B08 name Spring Framework 7.0.10-SNAPSHOT and B04 7.0.11-SNAPSHOT on both sides; the other six cases name the released 7.0.10 or 7.0.11 By setup agent of spring-03-boot (Claude Opus 5.5): Every pin is a Spring Boot 4.0.x maintenance snapshot (4.0.9- to 4.0.11-SNAPSHOT) whose own modules are built from the pin. repo.spring.io/snapshot is the profile's repository and allowed. A Framework snapshot it serves today may be a later build than the one the pin was tested against, or may be gone now that 7.0.10 and 7.0.11 are released. Where it is served, both sides of a case share it by digest, and the domain agent should say that the Framework jar was the served snapshot where a claim could depend on it. Where it is not, the task is withheld and the setup's fallback ladder applies.
- J6. B03: B03's named test class stays in the case and is not proposed for the Spring Boot build profile; no profile-proposal.json is written for this setup By setup agent of spring-03-boot (Claude Opus 5.5): The record flags B03's tests option because a profile holds tests only as defaultTests, the selector expand gives every Spring Boot landing that changed no test class. OriginTrackedPropertiesLoaderTests is the regression of one landing (#52989, whose changed resource test-properties.properties feeds compareToJavaProperties), not a fact about building the repository, and as a default it would run the wrong class for the next such case. Its receipt 6a70dae28ada shows the class at both pins (45 tests each side) and the transplant failing compareToJavaProperties alone, so it serves this case. Every other setting that made the ten tasks ready is already the profile's (skip-buildsrc-tests), so there is nothing reusable to propose. The flag stays in the record by design.

**Not yet in a build profile:**

- B03: its own setting is in no build profile (tests: ['core/spring-boot:org.springframework.boot.env.OriginTrackedPropertiesLoaderTests']). Propose the change to `jobs/profiles/spring-projects/spring-boot.json` in `profile-proposal.json` with its reason, revisions and judgment.

### What a domain agent may and may not rely on

**May rely on:**

- B01 landed-tests: ready at `tests-run` by receipt `1d7943eecd55`: the task ran through with no network on the base and the bundle the receipt names, and 55 test(s) executed.
- B01 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1d7943eecd55 --module MODULE`), not by hand.
- B01 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B01 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B01 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1d7943eecd55 --module MODULE`), not by hand.
- B01 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B01 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B01 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B02 landed-tests: ready at `tests-run` by receipt `808709f4e16d`: the task ran through with no network on the base and the bundle the receipt names, and 178 test(s) executed.
- B02 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 808709f4e16d --module MODULE`), not by hand.
- B02 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B02 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B02 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 808709f4e16d --module MODULE`), not by hand.
- B02 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B02 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B02 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B03 landed-tests: ready at `tests-run` by receipt `6a70dae28ada`: the task ran through with no network on the base and the bundle the receipt names, and 90 test(s) executed.
- B03 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6a70dae28ada --module MODULE`), not by hand.
- B03 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B03 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B03 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 6a70dae28ada --module MODULE`), not by hand.
- B03 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B03 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B03 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B04 landed-tests: ready at `tests-run` by receipt `d02286eeae61`: the task ran through with no network on the base and the bundle the receipt names, and 88 test(s) executed.
- B04 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write d02286eeae61 --module MODULE`), not by hand.
- B04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B04 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write d02286eeae61 --module MODULE`), not by hand.
- B04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B04 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B05 landed-tests: ready at `tests-run` by receipt `c13361ade4c0`: the task ran through with no network on the base and the bundle the receipt names, and 79 test(s) executed.
- B05 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c13361ade4c0 --module MODULE`), not by hand.
- B05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B05 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c13361ade4c0 --module MODULE`), not by hand.
- B05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B05 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B06 landed-tests: ready at `tests-run` by receipt `8be75261e07e`: the task ran through with no network on the base and the bundle the receipt names, and 268 test(s) executed.
- B06 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 8be75261e07e --module MODULE`), not by hand.
- B06 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B06 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B06 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 8be75261e07e --module MODULE`), not by hand.
- B06 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B06 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B06 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B07 landed-tests: ready at `tests-run` by receipt `41fb4c362988`: the task ran through with no network on the base and the bundle the receipt names, and 42 test(s) executed.
- B07 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 41fb4c362988 --module MODULE`), not by hand.
- B07 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B07 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B07 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 41fb4c362988 --module MODULE`), not by hand.
- B07 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B07 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B07 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B08 landed-tests: ready at `tests-run` by receipt `64cfc83f05bc`: the task ran through with no network on the base and the bundle the receipt names, and 45 test(s) executed.
- B08 landed-tests: at the fix, the runtime closure was kept: module/spring-boot-web-server: 17 entries, with the sibling jar(s) spring-boot-4.0.10-SNAPSHOT.jar, spring-boot-autoconfigure-4.0.10-SNAPSHOT.jar, spring-boot-test-4.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 64cfc83f05bc --module MODULE`), not by hand.
- B08 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B08 landed-tests: the job's build of the fix is bound to the build its resolution proved: 4 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B08 landed-tests: at the parent, the runtime closure was kept: module/spring-boot-web-server: 17 entries, with the sibling jar(s) spring-boot-4.0.10-SNAPSHOT.jar, spring-boot-autoconfigure-4.0.10-SNAPSHOT.jar, spring-boot-test-4.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 64cfc83f05bc --module MODULE`), not by hand.
- B08 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B08 landed-tests: the job's build of the parent is bound to the build its resolution proved: 4 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B08 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B09 landed-tests: ready at `tests-run` by receipt `49669d7ee97c`: the task ran through with no network on the base and the bundle the receipt names, and 5 test(s) executed.
- B09 landed-tests: at the fix, the runtime closure was kept: module/spring-boot-actuator: 91 entries, with the sibling jar(s) spring-boot-4.0.11-SNAPSHOT.jar, spring-boot-web-server-4.0.11-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 49669d7ee97c --module MODULE`), not by hand.
- B09 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B09 landed-tests: the job's build of the fix is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B09 landed-tests: at the parent, the runtime closure was kept: module/spring-boot-actuator: 91 entries, with the sibling jar(s) spring-boot-4.0.11-SNAPSHOT.jar, spring-boot-web-server-4.0.11-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 49669d7ee97c --module MODULE`), not by hand.
- B09 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B09 landed-tests: the job's build of the parent is bound to the build its resolution proved: 3 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B09 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.
- B10 landed-tests: ready at `tests-run` by receipt `0ce301d8dcd2`: the task ran through with no network on the base and the bundle the receipt names, and 56 test(s) executed.
- B10 landed-tests: at the fix, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0ce301d8dcd2 --module MODULE`), not by hand.
- B10 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B10 landed-tests: the job's build of the fix is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B10 landed-tests: at the parent, the runtime closure was kept: core/spring-boot: 33 entries. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 0ce301d8dcd2 --module MODULE`), not by hand.
- B10 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.8.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- B10 landed-tests: the job's build of the parent is bound to the build its resolution proved: 1 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- B10 landed-tests: it starts from the build profile of spring-projects/spring-boot (skip-buildsrc-tests); each side's record says which of its settings applied to that tree.

**May not rely on:**

- revision `ebd9a5094ee3286558fb30585daeb71fe1faa707` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `fbf092964d437bb92ffa7b75c3c6c0f405c8b666` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `07fc2a630ee9da4fa518f15d62b03d87a37588bc` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `54aa8e789e001ea43307d9ceb09eeb6f2031f2c4` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `0274313ccd4ecc8a669bcb0c5c447afa6cb4e51b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a5a20ef7269b31a92eac23ff946ac61460006bb1` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `574496a65b73da4589fee7e42929e213fb85d4f9` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `3b8d0143a891e4d4cd04ae1c6c507155fbb33c08` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `7c1bef5e4d7d74642eca5defe24beec37f57810f` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `9ef5b48b9a077778763fc95224136c3aec843144` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `26538599508a0a95c00c41298f8f2356a5a0436b` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a8113be3b9b1263fbebafcf50c6c17d9341c68e6` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `42b182259cc6d4f9ed67bb2f387fed7e6b2c4979` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `a9060ac592051d4fc91a164af81a79696d29f087` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `6e3602f4a3d208d15e48e250d28653c85d324d76` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `aaca41eb4262b0570d610d97e30857fb3cb17089` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `19fc0da6f84960233224b687af77b8e6fc2c49cd` of spring-boot is pinned by its id alone: unsigned (no signature).
- revision `dde2debdb0985a0e62e174c9c949cd356c2f8e24` of spring-boot is pinned by its id alone: unsigned (no signature).
