# Setup for boot-u01-u05-archives

The setup agent (Claude Opus 5.5) set up [`boot-u01-u05-archives.md`](boot-u01-u05-archives.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-15. It wrote no claims, examples, sidecars or
adapters and registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in
[`verification/setups/boot-u01-u05-archives/`](../../verification/setups/boot-u01-u05-archives/).

The case labels `U01`–`U05` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Changed main source |
|---|---|---|---|---|
| U01 | #52253 | `f1bbcc46` | `686fa06c` | `ZipContent.java` |
| U02 | #52299 | `1ddecc2a` | `b6f10bcb` | `ZipContent.java` |
| U03 | #52298 | `e0b90288` | `0ca82d92` | `ZipContent.java` |
| U04 | #52254 | `0ca82d92` | `1ddecc2a` | `ZipContent.java` |
| U05 | #52255 | `5b1c53df` | `7814f532` | `ZipEndOfCentralDirectoryRecord.java` |

Two commits are shared between cases: U03's fix is U04's parent (`0ca82d92`), and U04's fix is U02's parent
(`1ddecc2a`). The five cases have eight distinct commits. Each case is still built in its own task.

## What was asked

There is one request for the five cases ([`request.json`](../../verification/setups/boot-u01-u05-archives/request.json)):

- **Revisions:** both sides of every pair, by full commit id, with the pull request named beside them. The bare
  mirror `~/.cache/in-the-loop/git-mirrors/spring-boot.git` held one of the eight commits (`7814f532`), so the pin
  job (`pinNetwork: fetch`) fetches the rest from github.com.
- **One task per case from the task template, `landed-tests`, at `tests-run`,** keeping the runtime closure of
  `loader/spring-boot-loader`: each side's original module jar and its resolved runtime scope by digest. Each landing
  changed `ZipContentTests`, which the template runs at the fix and, where the parent holds it, at the parent.
- **Toolchain:** read by `expand` from the build profile
  ([`jobs/profiles/spring-projects/spring-boot.json`](../../jobs/profiles/spring-projects/spring-boot.json)) and
  from each pin's Gradle wrapper.
- **Where to resolve from**, in order: the S batch's full mirror on this machine, Maven Central, the Gradle plugin
  portal, and repo.spring.io's milestone and snapshot repositories (from the profile), all behind a Gradle door.
- **Keys:** the folder the S01–S50 Spring Boot setup retained.

## What was decided

The record below holds the judgment calls and their reasons.
