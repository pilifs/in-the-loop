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
  each, admitted at 14:19Z (`20261214-141953-resolve-…`).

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

Nothing.

### What was withheld, and why

- W01: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-1af7988e4dc4-w01-build-the-jars for readiness 1af7988e4dc4 has not finished
- W02: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-8638b10b059e-w02-build-the-jars for readiness 8638b10b059e has not finished
- W03: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-024fe6899ea6-w03-build-the-jars for readiness 024fe6899ea6 has not finished
- W04: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-2d9ee6bb7573-w04-build-the-jars for readiness 2d9ee6bb7573 has not finished
- W05: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-c968b51144b8-w05-build-the-jars for readiness c968b51144b8 has not finished
- W06: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-95059475674e-w06-build-the-jars for readiness 95059475674e has not finished
- W07: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-29de7a257a5c-w07-build-the-jars for readiness 29de7a257a5c has not finished
- W08: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-794a3c566409-w08-build-the-jars for readiness 794a3c566409 has not finished
- W09: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-71b74e8a06b1-w09-build-the-jars for readiness 71b74e8a06b1 has not finished
- W10: landed-tests at `tests-run`: waiting: resolution job 20261214-141953-resolve-e4d5bf7abbc8-w10-build-the-jars for readiness e4d5bf7abbc8 has not finished

### The judgment calls, and by whom

- J1. No routingIndex and no registered comparisons: the cases carry no comparison or plan By setup agent of spring-02-web (Claude Opus 5.5): The brief is a single-agent run's brief (llm-dlc/loops/spring-02-web.md, identical to the run input e49991dc), not a Proof Workflow entry; it has no .routing.json sibling, and no file in the repository holds its decision digests (subject-af0190bfc1b8 is a generic runtime subject). None of the ten pull requests has a comparison under verification/projects/. Registering a comparison freezes a plan with the brief's claims, which is the domain agent's work, so setup prepares the pins and tasks by case label (W01-W10), as spring-01-core's setup did (its J1).
- J2. Every case uses the task template with the runtime closure kept of the modules its brief caller uses: spring-web (W01, W08, W10); spring-web and spring-test (W02, W03, W04, W07); spring-webmvc and spring-test (W05, W09); spring-test and spring-webmvc (W06) By setup agent of spring-02-web (Claude Opus 5.5): The brief asks for the original module on each side with an independently compiled caller, an ordered classpath and matching Web, MVC, Core and Test artifacts. Spring's optional configuration extends each source set's runtimeClasspath (buildSrc OptionalDependenciesPlugin), so these closures carry what the callers name: Jakarta Servlet, Micrometer Observation, Reactor Core (through reactor-netty-http and reactor-test), the JAXB API, and spring-test's servlet, reactive and HTTP mocks with spring-webmvc and spring-web as sibling jars at the same pin. The domain agent writes each classpath with jobs/classpath.py write RECEIPT --module MODULE (again for the second module), not by hand.
- J3. W07: W07 keeps a detached closure jaxbProvider of com.sun.xml.bind:jaxb-impl:3.0.2 and jaxb-core:3.0.2 (inspectConfigurations), the same on both sides By setup agent of spring-02-web (Claude Opus 5.5): The brief asks for the Jakarta XML Binding API plus a compatible runtime provider, the same on both sides. spring-web's runtime closure has the API (jakarta.xml.bind-api 3.0.1) but no provider; the provider its own Jaxb2 converter tests run with is testRuntimeOnly com.sun.xml.bind:jaxb-core and jaxb-impl, which framework-platform pins at 3.0.2 at both W07 pins. A detached closure of those two release coordinates gives that provider by digest without resolving spring-test's whole test classpath. Read it with jobs/classpath.py write RECEIPT --module spring-web --scope jaxbProvider.
- J4. Every case asks for the level tests-run, with the template's default landed test classes; W03's task also builds and tests spring-webflux, which its landing changed By setup agent of spring-02-web (Claude Opus 5.5): Every landing changed at least one test class (W01: FormHttpMessageConverterTests, MultipartHttpMessageConverterTests, RestClientAdapterTests; W03: six observation convention tests in spring-web and spring-webflux; W09: three handler mapping tests; the others one each), so the regression can be seen to run at the fix and, where the parent holds the class, at the parent. The brief's claims are the domain agent's JVM observations on the built jars; the landed tests are evidence of intent.
- J5. Dependencies at a -SNAPSHOT version (micrometer-bom 1.18.1-SNAPSHOT, and reactor-bom 2026.0.1-SNAPSHOT where a pin names it) are resolved as repo.spring.io/snapshot serves them now, and recorded by digest By setup agent of spring-02-web (Claude Opus 5.5): The pins of W01-W06 are on main at 7.1.1-SNAPSHOT and their platform imports snapshot BOMs. repo.spring.io/snapshot is the profile's repository and allowed; a snapshot it serves today may be a later build than the one the pin was tested against in December 2026. The receipt's runtime closure names each resolved jar by coordinates and digest, which is what the domain agent's classpath uses on both sides of a case, so the two sides share them; the domain agent should say that the dependency was the served snapshot, not the one of the pin's date, where a claim could depend on it.

### What a domain agent may and may not rely on

**May rely on:**

Nothing.

**May not rely on:**

- W01 landed-tests: no readiness yet (waiting).
- W02 landed-tests: no readiness yet (waiting).
- W03 landed-tests: no readiness yet (waiting).
- W04 landed-tests: no readiness yet (waiting).
- W05 landed-tests: no readiness yet (waiting).
- W06 landed-tests: no readiness yet (waiting).
- W07 landed-tests: no readiness yet (waiting).
- W08 landed-tests: no readiness yet (waiting).
- W09 landed-tests: no readiness yet (waiting).
- W10 landed-tests: no readiness yet (waiting).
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
