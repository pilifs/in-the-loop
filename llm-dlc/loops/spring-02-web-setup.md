# Setup for spring-02-web

Setup of [`spring-02-web.md`](spring-02-web.md) through [`/run-setup`](../../.claude/skills/run-setup/SKILL.md),
on 2026-12-14, by its setup agent (Claude Opus 5.5). It writes no claims, examples, sidecars or adapters,
registers no comparison, and fetches, clones and builds nothing in its own shell: every such step is a job's. The
request and the jobs' outputs are in [`verification/setups/spring-02-web/`](../../verification/setups/spring-02-web/).

Case labels `W01`–`W10` are the brief's. They are this setup's labels, not example ids.

| Case | PR | Parent | Fix | Modules whose runtime closure is kept | Landed tests (changed test classes) |
|---|---|---|---|---|---|
| W01 | #37857 | `b87492c8` | `3e21b82f` | `spring-web` | `FormHttpMessageConverterTests`, `MultipartHttpMessageConverterTests`, `RestClientAdapterTests` |
| W02 | #37850 | `9dd7a2b0` | `0a9d70ca` | `spring-web`, `spring-test` | `ServerRequestObservationContextTests` |
| W03 | #37849 | `0a9d70ca` | `d3a75df5` | `spring-web`, `spring-test` | five observation convention tests in `spring-web`, one in `spring-webflux` |
| W04 | #37830 | `feafc11c` | `36e544dc` | `spring-web`, `spring-test` | `WebExchangeDataBinderTests` |
| W05 | #37806 | `598765ff` | `41da9d6b` | `spring-webmvc`, `spring-test` | `HandlerFunctionAdapterTests` |
| W06 | #37791 | `7b5ed7cd` | `6d0d9592` | `spring-test`, `spring-webmvc` | `MockMvcRequestAttributesTests` |
| W07 | #37711 | `bf18bcd4` | `ef3426f0` | `spring-web`, `spring-test`, and the JAXB provider (`jaxbProvider`) | `Jaxb2CollectionHttpMessageConverterTests` |
| W08 | #37412 | `11d2c457` | `43974162` | `spring-web` | `ClientHttpConnectorTests` |
| W09 | #37272 | `12cf9b7d` | `f6e53b76` | `spring-webmvc`, `spring-test` | `RouterFunctionMappingTests`, `SimpleUrlHandlerMappingTests`, `RequestMappingInfoHandlerMappingTests` |
| W10 | #37224 | `815911b3` | `130b0ec5` | `spring-web` | `HttpHeadersTests` |

W03's parent is W02's fix (`0a9d70ca`): the two cases share that revision.

## What was asked

One request for the ten cases ([`request.json`](../../verification/setups/spring-02-web/request.json)):

- **Revisions:** both sides of every pair by full commit id, from the bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-projects/spring-framework.git`, which held all 19 distinct commits, with
  the pull request named beside them.
- **One task a case from the task template, `landed-tests`, at `tests-run`:** every landing changed a test class.
  Each keeps the runtime closure of the modules the brief's caller uses, so the domain agent has each side's original
  module, its sibling jars at the same pin and the resolved runtime scope by digest. Spring's `optional`
  configuration extends each source set's runtime class path, so these closures already hold Jakarta Servlet,
  Micrometer Observation, Reactor Core and the JAXB API; `spring-test` brings the servlet, reactive and HTTP mocks
  with `spring-web` and `spring-webmvc` as siblings at the same pin. W07 also keeps a detached closure,
  `jaxbProvider`, of the JAXB provider spring-web's own tests run with (`com.sun.xml.bind:jaxb-impl` and
  `jaxb-core` 3.0.2), the same on both sides.
- **Toolchain:** as `expand` read it from the profile and each pin's wrapper: Temurin 17, 21 and 25 from
  `~/.sdkman/candidates/java/`, the build on JDK 25; Gradle 9.7.1 (W09, W10), 9.8.0 (W08), 9.9.2 (W07) and 9.9.3
  (W01–W06).
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (the profile's), behind a Gradle door.

## What happened

- **Pin.** The pin job `20261214-143000-spring-02-web-pin-pin-663c97fd` passed (collected in the main checkout):
  the input lock holds 27 entries (19 revisions, three JDKs, four Gradle distributions) with no problems.
- **Tasks.** Ten readiness operations and the batch `spring-02-web` of ten jobs, one a case; one resolution job
  each, admitted at 14:19Z (`20261214-141953-resolve-…`). All ten resolutions published a receipt at `ready`,
  each with one fetch run behind the door and one offline run that passed, and all ten task jobs
  (`20261214-143000-spring-02-web-wNN-landed-tests-…`) passed on the prepared inputs; `setup.py wait --phase
  tasks` settled at 15:39Z, reading the results where the main checkout's runner collected them. Tests executed
  per receipt: W01 162, W02 11, W03 220, W04 36, W05 15, W06 13, W07 27, W08 103, W09 147, W10 166.
- **Nothing withheld, nothing fetched from outside the list.** No receipt carries a warning, and `pipeline.py
  sources` has no proposal for this batch.
- **W07's JAXB provider** is in its receipt as the detached scope `jaxbProvider` of `spring-web` on both sides
  (jaxb-impl and jaxb-core 3.0.2 with jakarta.xml.bind-api 3.0.1 and jakarta.activation 2.0.1, by digest).
- **W06's parent is build-only**: the parent holds none of the landed test classes, so the template ran no test
  there (the record says so under what may not be relied on). The parent's jars are built and bound, which is what
  the brief's own callers need.
- **Signatures:** 13 of the 19 revisions are unsigned and 6 are signed by key `B5690EEEBB952194`, which the
  batch does not hold, so each is pinned by its commit id alone. None failed to verify.
- **Versions on each side:** W01–W07 build 7.1.1-SNAPSHOT, W09 and W10 7.1.0-SNAPSHOT, W08 (the 7.0.x
  line) 7.0.10-SNAPSHOT; the sibling jars in each closure are the pin's own build.

## What was decided

The judgment calls are in the record below with their reasons: no routing index or comparison registration (the
brief has no routing record and is a single-agent run's brief); which modules' runtime closures each case keeps;
W07's JAXB provider; `tests-run` for every case; and how the snapshot dependencies of the `main` pins are taken.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/spring-02-web/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- W01: landed-tests at `tests-run` (parent `b87492c8cc057ea3028d1a1db4a33a52e8805422`, fix `3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea`), https://github.com/spring-projects/spring-framework/pull/37857
- W02: landed-tests at `tests-run` (parent `9dd7a2b0575f9e918be3f0847b300b58ab2d38a6`, fix `0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120`), https://github.com/spring-projects/spring-framework/pull/37850
- W03: landed-tests at `tests-run` (parent `0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120`, fix `d3a75df5a800d1235addca1cc2c96a5a140e48f2`), https://github.com/spring-projects/spring-framework/pull/37849
- W04: landed-tests at `tests-run` (parent `feafc11c3c36e92da7f77079856bc8cef8fd1433`, fix `36e544dc1cb4a0358a13998e3b86502b11e30f0d`), https://github.com/spring-projects/spring-framework/pull/37830
- W05: landed-tests at `tests-run` (parent `598765ffabfb92a3228f99cacdcec726ee20dba0`, fix `41da9d6b1dca0936ba71ea60d5ef7512e95703c6`), https://github.com/spring-projects/spring-framework/pull/37806
- W06: landed-tests at `tests-run` (parent `7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef`, fix `6d0d9592db5525f4ada02560eaed6d2eeb8eb171`), https://github.com/spring-projects/spring-framework/pull/37791
- W07: landed-tests at `tests-run` (parent `bf18bcd4c977f83084a057ed8c3b31b20af969bd`, fix `ef3426f033060917e38d519c43dc47f30c036774`), https://github.com/spring-projects/spring-framework/pull/37711
- W08: landed-tests at `tests-run` (parent `11d2c457e7bc32cc3670dbedc6a47503757fdd6f`, fix `4397416220525eb7e4dea6e2c4c97f2185bd64f9`), https://github.com/spring-projects/spring-framework/pull/37412
- W09: landed-tests at `tests-run` (parent `12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5`, fix `f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29`), https://github.com/spring-projects/spring-framework/pull/37272
- W10: landed-tests at `tests-run` (parent `815911b39cab66c1e353bd871bf8f416b2b1a71b`, fix `130b0ec50cd7cc0f89aa035d21086a8b66fa3e13`), https://github.com/spring-projects/spring-framework/pull/37224
- Resolved from, in order: `file://~/.cache/in-the-loop/readiness-gates/s-full-mirror/`, `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`, `https://repo.spring.io/milestone/`, `https://repo.spring.io/snapshot/`.
- The request is `verification/setups/spring-02-web/request.json`, asked by the setup agent of llm-dlc/loops/spring-02-web.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/spring-02-web/input-lock.json` (pinned, 27 entries).

### What is ready, at which level, by which receipt

- W01: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/1af7988e4dc4e0dd2fb1e1e4eacc65de974ac088a864bf5fbeafd023dce73742.json` (1 fetch run and 1 offline run(s), 162 test(s) executed). Lock entries: `revision:spring-framework@3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea`, `revision:spring-framework@b87492c8cc057ea3028d1a1db4a33a52e8805422`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w01-landed-tests-4b5c248d`: passed.
- W02: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/8638b10b059eb982b00a55e3251563f15f56512789f44a1c2b54511555559cd8.json` (1 fetch run and 1 offline run(s), 11 test(s) executed). Lock entries: `revision:spring-framework@0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120`, `revision:spring-framework@9dd7a2b0575f9e918be3f0847b300b58ab2d38a6`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w02-landed-tests-9b2a7b73`: passed.
- W03: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/024fe6899ea6c1f56cedd545986f45ce6617d03e91684bce1955e06a39d1dd98.json` (1 fetch run and 1 offline run(s), 220 test(s) executed). Lock entries: `revision:spring-framework@0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120`, `revision:spring-framework@d3a75df5a800d1235addca1cc2c96a5a140e48f2`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w03-landed-tests-516f6d03`: passed.
- W04: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/2d9ee6bb75732ddd5c392cb359f0af82a621ee49eeb5195d91669229570ceb13.json` (1 fetch run and 1 offline run(s), 36 test(s) executed). Lock entries: `revision:spring-framework@36e544dc1cb4a0358a13998e3b86502b11e30f0d`, `revision:spring-framework@feafc11c3c36e92da7f77079856bc8cef8fd1433`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w04-landed-tests-8f37f4f9`: passed.
- W05: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/c968b51144b8c99251d950ada61a9878cc9094cdeee0c781e4e2cabcfd1be166.json` (1 fetch run and 1 offline run(s), 15 test(s) executed). Lock entries: `revision:spring-framework@41da9d6b1dca0936ba71ea60d5ef7512e95703c6`, `revision:spring-framework@598765ffabfb92a3228f99cacdcec726ee20dba0`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w05-landed-tests-58455b71`: passed.
- W06: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/95059475674e12d6de2ec611eaa5106c1699ec9b01bfacfdb3527375c6fa05c0.json` (1 fetch run and 1 offline run(s), 13 test(s) executed). Lock entries: `revision:spring-framework@6d0d9592db5525f4ada02560eaed6d2eeb8eb171`, `revision:spring-framework@7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef`, `tool:gradle-9.9.3`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w06-landed-tests-8505b4ec`: passed.
- W07: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/29de7a257a5c4ad853ad7fd82cedae759e29d8d42f4318c8e7e45f4e211a3046.json` (1 fetch run and 1 offline run(s), 27 test(s) executed). Lock entries: `revision:spring-framework@bf18bcd4c977f83084a057ed8c3b31b20af969bd`, `revision:spring-framework@ef3426f033060917e38d519c43dc47f30c036774`, `tool:gradle-9.9.2`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w07-landed-tests-5dfcfaf0`: passed.
- W08: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/794a3c566409825a39aff8ab461c56548fa239349491c1da8431a4f6b8981274.json` (1 fetch run and 1 offline run(s), 103 test(s) executed). Lock entries: `revision:spring-framework@11d2c457e7bc32cc3670dbedc6a47503757fdd6f`, `revision:spring-framework@4397416220525eb7e4dea6e2c4c97f2185bd64f9`, `tool:gradle-9.8.0`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w08-landed-tests-21dc43dc`: passed.
- W09: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/71b74e8a06b1879642b452ab8300f6d71ff5465cfd14d28b2edda8d28c6c67bc.json` (1 fetch run and 1 offline run(s), 147 test(s) executed). Lock entries: `revision:spring-framework@12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5`, `revision:spring-framework@f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29`, `tool:gradle-9.7.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w09-landed-tests-c642da03`: passed.
- W10: landed-tests at `tests-run`, by receipt `verification/readiness/receipts/e4d5bf7abbc8beb6a8eb4d23e3d3296d65e45013932f931137e3c9b0437f7391.json` (1 fetch run and 1 offline run(s), 166 test(s) executed). Lock entries: `revision:spring-framework@130b0ec50cd7cc0f89aa035d21086a8b66fa3e13`, `revision:spring-framework@815911b39cab66c1e353bd871bf8f416b2b1a71b`, `tool:gradle-9.7.1`, `tool:jdk-17.0.21-9`, `tool:jdk-21.0.13-9-LTS`, `tool:jdk-25.0.5-8-LTS`. Job `20261214-143000-spring-02-web-w10-landed-tests-ce714b26`: passed.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan By setup agent of spring-02-web (Claude Opus 5.5): The brief is a single-agent run's brief (llm-dlc/loops/spring-02-web.md, identical to the run input e49991dc), not a Proof Workflow entry; it has no .routing.json sibling, and no file in the repository holds its decision digests (subject-af0190bfc1b8 is a generic runtime subject). None of the ten pull requests has a comparison under verification/projects/. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label (W01-W10), as spring-01-core's setup did (its J1).
- J2. Every case uses the task template with the runtime closure kept of the modules its brief caller uses: spring-web (W01, W08, W10); spring-web and spring-test (W02, W03, W04, W07); spring-webmvc and spring-test (W05, W09); spring-test and spring-webmvc (W06) By setup agent of spring-02-web (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller, an ordered classpath and matching Web, MVC, Core and Test artifacts. Spring's optional configuration extends each source set's runtimeClasspath (buildSrc OptionalDependenciesPlugin), so these closures carry what the callers name: Jakarta Servlet, Micrometer Observation, Reactor Core (through reactor-netty-http and reactor-test), the JAXB API, and spring-test's servlet, reactive and HTTP mocks with spring-webmvc and spring-web as sibling jars at the same pin. The domain agent writes each classpath with jobs/classpath.py write RECEIPT --module MODULE (again for the second module), not by hand.
- J3. W07: W07 keeps a detached closure jaxbProvider of com.sun.xml.bind:jaxb-impl:3.0.2 and jaxb-core:3.0.2 (inspectConfigurations), the same on both sides By setup agent of spring-02-web (Claude Opus 5.5): The brief asks for the Jakarta XML Binding API plus a compatible runtime provider, the same on both sides. spring-web's runtime closure has the API (jakarta.xml.bind-api 3.0.1) but no provider; the provider its own Jaxb2 converter tests run with is testRuntimeOnly com.sun.xml.bind:jaxb-core and jaxb-impl, which framework-platform pins at 3.0.2 at both W07 pins. A detached closure of those two release coordinates gives that provider by digest without resolving spring-test's whole test classpath. Read it with jobs/classpath.py write RECEIPT --module spring-web --scope jaxbProvider.
- J4. Every case asks for the level tests-run, with the template's default landed test classes; W03's task also builds and tests spring-webflux, which its landing changed By setup agent of spring-02-web (Claude Opus 5.5): Every landing changed at least one test class (W01: FormHttpMessageConverterTests, MultipartHttpMessageConverterTests, RestClientAdapterTests; W03: six observation convention tests in spring-web and spring-webflux; W09: three handler mapping tests; the others one each), so the regression can be seen to run at the fix and, where the parent holds the class, at the parent. The brief's claims are the domain agent's JVM observations on the built jars; the landed tests are evidence of intent.
- J5. Dependencies at a -SNAPSHOT version (micrometer-bom 1.18.1-SNAPSHOT, and reactor-bom 2026.0.1-SNAPSHOT where a pin names it) are resolved as repo.spring.io/snapshot serves them now, and recorded by digest By setup agent of spring-02-web (Claude Opus 5.5): The pins of W01-W06 are on main at 7.1.1-SNAPSHOT and their platform imports snapshot BOMs. repo.spring.io/snapshot is the profile's repository and allowed; a snapshot it serves today may be a later build than the one the pin was tested against in December 2026. The receipt's runtime closure names each resolved jar by coordinates and digest, which is what the domain agent's classpath uses on both sides of a case, so the two sides share them; the domain agent should say that the dependency was the served snapshot, not the one of the pin's date, where a claim could depend on it.

### What a domain agent may and may not rely on

**May rely on:**

- W01 landed-tests: ready at `tests-run` by receipt `1af7988e4dc4`: the task ran through with no network on the base and the bundle the receipt names, and 162 test(s) executed.
- W01 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W01 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1af7988e4dc4 --module MODULE`), not by hand.
- W01 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W01 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W01 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W01 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 1af7988e4dc4 --module MODULE`), not by hand.
- W01 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W01 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W02 landed-tests: ready at `tests-run` by receipt `8638b10b059e`: the task ran through with no network on the base and the bundle the receipt names, and 11 test(s) executed.
- W02 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W02 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 8638b10b059e --module MODULE`), not by hand.
- W02 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W02 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W02 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W02 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 8638b10b059e --module MODULE`), not by hand.
- W02 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W02 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W03 landed-tests: ready at `tests-run` by receipt `024fe6899ea6`: the task ran through with no network on the base and the bundle the receipt names, and 220 test(s) executed.
- W03 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W03 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar; spring-webflux: 109 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-context-support-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 024fe6899ea6 --module MODULE`), not by hand.
- W03 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 2 test JVM(s), by the task template: the build's own argLine was not changed.
- W03 landed-tests: the job's build of the fix is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W03 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W03 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar; spring-webflux: 109 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-context-support-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 024fe6899ea6 --module MODULE`), not by hand.
- W03 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 2 test JVM(s), by the task template: the build's own argLine was not changed.
- W03 landed-tests: the job's build of the parent is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W04 landed-tests: ready at `tests-run` by receipt `2d9ee6bb7573`: the task ran through with no network on the base and the bundle the receipt names, and 36 test(s) executed.
- W04 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W04 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2d9ee6bb7573 --module MODULE`), not by hand.
- W04 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W04 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W04 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W04 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 2d9ee6bb7573 --module MODULE`), not by hand.
- W04 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W04 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W05 landed-tests: ready at `tests-run` by receipt `c968b51144b8`: the task ran through with no network on the base and the bundle the receipt names, and 15 test(s) executed.
- W05 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W05 landed-tests: at the fix, the runtime closure was kept: spring-webmvc: 74 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-context-support-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c968b51144b8 --module MODULE`), not by hand.
- W05 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W05 landed-tests: the job's build of the fix is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W05 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W05 landed-tests: at the parent, the runtime closure was kept: spring-webmvc: 74 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-context-support-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write c968b51144b8 --module MODULE`), not by hand.
- W05 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W05 landed-tests: the job's build of the parent is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W06 landed-tests: ready at `tests-run` by receipt `95059475674e`: the task ran through with no network on the base and the bundle the receipt names, and 13 test(s) executed.
- W06 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W06 landed-tests: at the fix, the runtime closure was kept: spring-test: 116 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-jdbc-7.1.1-SNAPSHOT.jar, spring-orm-7.1.1-SNAPSHOT.jar, spring-tx-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar, spring-webflux-7.1.1-SNAPSHOT.jar, spring-webmvc-7.1.1-SNAPSHOT.jar, spring-websocket-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 95059475674e --module MODULE`), not by hand.
- W06 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.18.17.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W06 landed-tests: the job's build of the fix is bound to the build its resolution proved: 13 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W06 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W06 landed-tests: at the parent, the runtime closure was kept: spring-test: 116 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-jdbc-7.1.1-SNAPSHOT.jar, spring-orm-7.1.1-SNAPSHOT.jar, spring-tx-7.1.1-SNAPSHOT.jar, spring-web-7.1.1-SNAPSHOT.jar, spring-webflux-7.1.1-SNAPSHOT.jar, spring-webmvc-7.1.1-SNAPSHOT.jar, spring-websocket-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 95059475674e --module MODULE`), not by hand.
- W06 landed-tests: the job's build of the parent is bound to the build its resolution proved: 13 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W07 landed-tests: ready at `tests-run` by receipt `29de7a257a5c`: the task ran through with no network on the base and the bundle the receipt names, and 27 test(s) executed.
- W07 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W07 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29de7a257a5c --module MODULE`), not by hand.
- W07 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W07 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W07 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W07 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.1-SNAPSHOT.jar, spring-beans-7.1.1-SNAPSHOT.jar, spring-context-7.1.1-SNAPSHOT.jar, spring-core-7.1.1-SNAPSHOT.jar, spring-expression-7.1.1-SNAPSHOT.jar, spring-oxm-7.1.1-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 29de7a257a5c --module MODULE`), not by hand.
- W07 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W07 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W08 landed-tests: ready at `tests-run` by receipt `794a3c566409`: the task ran through with no network on the base and the bundle the receipt names, and 103 test(s) executed.
- W08 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W08 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.0.10-SNAPSHOT.jar, spring-beans-7.0.10-SNAPSHOT.jar, spring-context-7.0.10-SNAPSHOT.jar, spring-core-7.0.10-SNAPSHOT.jar, spring-expression-7.0.10-SNAPSHOT.jar, spring-oxm-7.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 794a3c566409 --module MODULE`), not by hand.
- W08 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W08 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W08 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W08 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.0.10-SNAPSHOT.jar, spring-beans-7.0.10-SNAPSHOT.jar, spring-context-7.0.10-SNAPSHOT.jar, spring-core-7.0.10-SNAPSHOT.jar, spring-expression-7.0.10-SNAPSHOT.jar, spring-oxm-7.0.10-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 794a3c566409 --module MODULE`), not by hand.
- W08 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W08 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W09 landed-tests: ready at `tests-run` by receipt `71b74e8a06b1`: the task ran through with no network on the base and the bundle the receipt names, and 147 test(s) executed.
- W09 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W09 landed-tests: at the fix, the runtime closure was kept: spring-webmvc: 74 entries, with the sibling jar(s) spring-aop-7.1.0-SNAPSHOT.jar, spring-beans-7.1.0-SNAPSHOT.jar, spring-context-7.1.0-SNAPSHOT.jar, spring-context-support-7.1.0-SNAPSHOT.jar, spring-core-7.1.0-SNAPSHOT.jar, spring-expression-7.1.0-SNAPSHOT.jar, spring-oxm-7.1.0-SNAPSHOT.jar, spring-web-7.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 71b74e8a06b1 --module MODULE`), not by hand.
- W09 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W09 landed-tests: the job's build of the fix is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W09 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W09 landed-tests: at the parent, the runtime closure was kept: spring-webmvc: 74 entries, with the sibling jar(s) spring-aop-7.1.0-SNAPSHOT.jar, spring-beans-7.1.0-SNAPSHOT.jar, spring-context-7.1.0-SNAPSHOT.jar, spring-context-support-7.1.0-SNAPSHOT.jar, spring-core-7.1.0-SNAPSHOT.jar, spring-expression-7.1.0-SNAPSHOT.jar, spring-oxm-7.1.0-SNAPSHOT.jar, spring-web-7.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write 71b74e8a06b1 --module MODULE`), not by hand.
- W09 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W09 landed-tests: the job's build of the parent is bound to the build its resolution proved: 9 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W10 landed-tests: ready at `tests-run` by receipt `e4d5bf7abbc8`: the task ran through with no network on the base and the bundle the receipt names, and 166 test(s) executed.
- W10 landed-tests: at the fix, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W10 landed-tests: at the fix, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.0-SNAPSHOT.jar, spring-beans-7.1.0-SNAPSHOT.jar, spring-context-7.1.0-SNAPSHOT.jar, spring-core-7.1.0-SNAPSHOT.jar, spring-expression-7.1.0-SNAPSHOT.jar, spring-oxm-7.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e4d5bf7abbc8 --module MODULE`), not by hand.
- W10 landed-tests: at the fix, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W10 landed-tests: the job's build of the fix is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).
- W10 landed-tests: at the parent, the build was offered each JDK as the release it is, checked by the step before anything was built on it: 17.0.21+9, 21.0.13+9-LTS, 25.0.5+8-LTS. None was offered as another version.
- W10 landed-tests: at the parent, the runtime closure was kept: spring-web: 106 entries, with the sibling jar(s) spring-aop-7.1.0-SNAPSHOT.jar, spring-beans-7.1.0-SNAPSHOT.jar, spring-context-7.1.0-SNAPSHOT.jar, spring-core-7.1.0-SNAPSHOT.jar, spring-expression-7.1.0-SNAPSHOT.jar, spring-oxm-7.1.0-SNAPSHOT.jar. A caller's class path is made from the receipt (`python3 jobs/classpath.py write e4d5bf7abbc8 --module MODULE`), not by hand.
- W10 landed-tests: at the parent, Byte Buddy's agent (byte-buddy-agent-1.17.7.jar) was loaded at the start of 1 test JVM(s), by the task template: the build's own argLine was not changed.
- W10 landed-tests: the job's build of the parent is bound to the build its resolution proved: 7 archive(s) by their bytes, 0 by their entries (the same names with the same contents, whatever their times and order).

**May not rely on:**

- W06 landed-tests: its parent side is build-only, decided by the task template and not set by hand: the parent holds none of the landed test classes. No test ran at the parent; the transplant step is what runs the fix's tests on the parent's code.
- revision `b87492c8cc057ea3028d1a1db4a33a52e8805422` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `3e21b82fabdefc7e0c82bd9aca29a9f2fb2caaea` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `9dd7a2b0575f9e918be3f0847b300b58ab2d38a6` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `0a9d70caec4a0fa7fbe67c525b0a46fdf3a41120` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `d3a75df5a800d1235addca1cc2c96a5a140e48f2` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `feafc11c3c36e92da7f77079856bc8cef8fd1433` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `36e544dc1cb4a0358a13998e3b86502b11e30f0d` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `598765ffabfb92a3228f99cacdcec726ee20dba0` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `41da9d6b1dca0936ba71ea60d5ef7512e95703c6` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `7b5ed7cd1b0e8c5929e1cdb14f0ff788572e1eef` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `6d0d9592db5525f4ada02560eaed6d2eeb8eb171` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `bf18bcd4c977f83084a057ed8c3b31b20af969bd` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `ef3426f033060917e38d519c43dc47f30c036774` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `11d2c457e7bc32cc3670dbedc6a47503757fdd6f` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `4397416220525eb7e4dea6e2c4c97f2185bd64f9` of spring-framework is pinned by its id alone: signed, key not held: not checked (key `B5690EEEBB952194`).
- revision `12cf9b7d5420eb4f81be56aee5e7ad29727f4ba5` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `f6e53b76ae80d4cb2ec1eda6c409a9896c89aa29` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `815911b39cab66c1e353bd871bf8f416b2b1a71b` of spring-framework is pinned by its id alone: unsigned (no signature).
- revision `130b0ec50cd7cc0f89aa035d21086a8b66fa3e13` of spring-framework is pinned by its id alone: unsigned (no signature).
