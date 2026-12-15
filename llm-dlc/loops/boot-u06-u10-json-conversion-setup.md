# Setup for boot-u06-u10-json-conversion

The setup agent (Claude Opus 5.5) set up [`boot-u06-u10-json-conversion.md`](boot-u06-u10-json-conversion.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u06-u10-json-conversion/`](../../verification/setups/boot-u06-u10-json-conversion/).

The case labels `U06`–`U10` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source (core/spring-boot) |
|---|---|---|---|---|
| U06 | #52179 | `686fa06c` | `a6332d94` | `json/BasicJsonParser.java` |
| U07 | #52182 | `14793c32` | `ff4b7a2f` | `json/BasicJsonParser.java` |
| U08 | #52843 | `e3f7b5b6` | `936fa10b` | `json/JsonValueWriter.java` |
| U09 | #51464 | `61a62d56` | `30f54169` | `json/AppendableByteArray.java` |
| U10 | #51892 | `9e935889` | `e4b2ecf9` | `convert/PeriodStyle.java` |

U06's parent `686fa06c` is also U01's fix in boot-u01-u05-archives. U06's fix (`a6332d94`) and U07's parent
(`14793c32`) differ. Each case is built in its own task.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u06-u10-json-conversion/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held five of the ten commits (`686fa06c`, `e3f7b5b6`,
  `936fa10b`, `61a62d56`, `30f54169`), so the pin job (`pinNetwork: fetch`) fetches the rest from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `core/spring-boot`: each side's original module jar and its resolved runtime scope by digest. Each landing changed
  a test class beside its main class, which the template runs at the fix and, where the parent holds it, at the
  parent (the abstract `AbstractJsonParserTests` through its concrete subclasses).
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json), with
  its conditional `-x :buildSrc:test` rule) and from each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons. In short:

- **J1:** no routing index and no registered comparison. The cases go by the brief's labels.
- **J2:** every case uses the task template at `tests-run`, with the runtime closure of `core/spring-boot`.
- **J3:** the first pin job (`…-pin-d108a336`) passed, but `setup.py lock` refused its output. The runner's newer
  `setup.py` (change `ouzystkp`, not on develop) recorded the mirror it unshallowed as `how: unshallowed`, which
  `jobs/schema/input-lock.schema.json` does not list. Setup changes nothing under `jobs/` and did not write the lock
  by hand; the defect is reported. After that job the mirror held all ten pins and was no longer shallow, so the
  second pin (`…-pin-3b3cd063`), which `expand`'s tools needed anyway, recorded it as `held`, and its lock was
  written: pinned, 15 entries.

`expand` read JDK 25.0.5 from the profile and each pin's Gradle wrapper: 9.8.1 for U06 and U07, 9.9.2 for U08, and
9.7.0 for U09 and U10. It set the profile's `skip-buildsrc-tests` for every case.
