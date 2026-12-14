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
- how the Framework snapshot dependencies of B02, B04, B07 and B08 are taken.
