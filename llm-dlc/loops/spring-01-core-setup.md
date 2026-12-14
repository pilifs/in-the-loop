# Setup for spring-01-core

Setup of [`spring-01-core.md`](spring-01-core.md) through [`/run-setup`](../../.claude/skills/run-setup/SKILL.md),
on 2026-12-14, by its setup agent (Claude Opus 5.5). It writes no claims, examples, sidecars or adapters,
registers no comparison, and fetches, clones and builds nothing in its own shell: every such step is a job's. The
request and the jobs' outputs are in [`verification/setups/spring-01-core/`](../../verification/setups/spring-01-core/).

Case labels `C01`–`C10` are the brief's. They are this setup's labels, not example ids.

| Case | PR | Parent | Fix | Module (runtime closure kept) | Landed test |
|---|---|---|---|---|---|
| C01 | #37737 | `ecd5e5ee` | `9d3ca114` | `spring-core` | none (builds) |
| C02 | #37865 | `968d10cb` | `6f5ec3a0` | `spring-core` | `LinkedCaseInsensitiveMapTests` |
| C03 | #37395 | `9b93e5f6` | `afaa8fdd` | `spring-core` | none (builds) |
| C04 | #36915 | `42c0a9bc` | `d4fa386f` | `spring-core` | `XMLEventStreamReaderTests` |
| C05 | #36965 | `2b5229ff` | `4a803961` | `spring-core` | `ValueCodeGeneratorTests` |
| C06 | #37437 | `f19cc58e` | `b7edfc51` | `spring-core` | `RetryPolicyTests` |
| C07 | #37415 | `2c4183c3` | `bba81421` | `spring-core` | `MergedAnnotationCollectorsTests` |
| C08 | #37413 | `46c87e45` | `9b14f1c0` | `spring-core` | `AnnotatedElementUtilsTests` |
| C09 | #36919 | `34ed7a5e` | `6316c06a` | `spring-core` | `AbstractMethodMetadataTests` (via its concrete subclasses) |
| C10 | #37702 | `f2b1a54b` | `162f89b1` | `spring-context` | `MBeanExporterTests` |

## What was asked

One request for the ten cases ([`request.json`](../../verification/setups/spring-01-core/request.json)):

- **Revisions:** both sides of every pair by full commit id, from the bare mirror
  `~/.cache/in-the-loop/git-mirrors/spring-projects/spring-framework.git`, with the pull request named beside them.
  The mirror held 18 of the 20 commits; C02's two (#37865) are fetched by the pin job from
  `https://github.com/spring-projects/` (allowed since 2026-11-29), `pinNetwork: fetch`.
- **One task a case from the task template, `landed-tests`,** with the runtime closure of `spring-core` (C01–C09) or
  `spring-context` (C10) kept, so the domain agent has each side's original module, its sibling jars at the same
  pin and the resolved runtime scope by digest. `tests-run` where the landing changed a test class, `builds` for
  C01 and C03, whose landings changed none.
- **Toolchain:** as `expand` read it from the profile and each pin's wrapper: Temurin 17, 21 and 25 from
  `~/.sdkman/candidates/java/`, the build on JDK 25; Gradle 9.7.1 (C05, C09), 9.8.0 (C03, C07, C08), 9.8.1 (C04,
  C06) and 9.9.2 (C01, C10), each pinned by the publisher's checksum this machine kept.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (the profile's), behind a Gradle door.

## What happened

- **Pin.** The first pin job (`20261214-070000-spring-01-core-pin-pin-5625bdd8`) passed with 28 entries and no
  problems, and brought C02's two commits into the mirror. `expand` then wrote C02's task and added the Gradle 9.9.3
  distribution its wrapper names, so the request was pinned again (`…-pin-e8d35351`, passed): the input lock holds
  29 entries (20 revisions, three JDKs, five Gradle distributions) with no problems.
- **Tasks.** Ten readiness operations and the batch `spring-01-core` of ten jobs, committed with `(verification
  pending)`; one resolution job each was admitted at 08:14Z (`20261214-081407-resolve-…`). The setup record below is
  written once they settle.

## What was decided

The judgment calls are in the record below with their reasons: no routing index or comparison registration (the
brief has no routing record and is a Brief Workflow entry); the runtime closure for every case; C01 and C03 at
`builds`; C09's abstract landed test run through its subclasses.
