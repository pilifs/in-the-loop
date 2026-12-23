# Setup for proof-01-arithmetic

The setup agent set up [`proof-01-arithmetic.md`](../../briefs/accepted/proof-01-arithmetic.md) through
[`/run-setup`](../../.claude/skills/run-setup/SKILL.md) on 2026-12-23. It wrote no claims, examples, sidecars or
adapters, and it registered no comparison. It fetched, cloned and built nothing in its own shell: jobs did all of that.
The request and the jobs' outputs are in [`verification/setups/proof-01-arithmetic/`](../../verification/setups/proof-01-arithmetic/).

The case labels `A1`–`A7` come from the brief. They label this setup's cases and are not example ids.

| Case | PR | Parent | Fix | Module / Focus |
|---|---|---|---|---|
| A1 | `apache/commons-lang#1749` | `1a7ffb62400e` | `98dc24990bf9` | `BitField` (`org.apache.commons.lang3`) |
| A2 | `FasterXML/jackson-core#1203` | `f46b4d5bedf5` | `b2e382a73b48` | `NumberOutput` (`com.fasterxml.jackson.core.io`) |
| A3 | `apache/commons-lang#1865` | `ef7586831c78` | `355f246760ca` | `Fraction` (`org.apache.commons.lang3.math`) |
| A4 | `apache/avro#2520` | `119c3fc99203` | `abe6d421e82f` | `lang/java/avro` (`TimePeriod`, `Conversions`, `LogicalTypes`) |
| A5 | `ThreeTen/threeten-extra#433` | `9b5e316f5fad` | `cad4ef4bdf20` | `OffsetDate` (`org.threeten.extra`) |
| A6 | `apache/commons-lang#1718` | `034fea0a8d8b` | `3e50a7f9cf10` | `ArrayUtils` (`org.apache.commons.lang3`) |
| A7 | `apache/commons-numbers#223` | `e7c172d2f4c7` | `8cfc04e8719d` | `commons-numbers-core` (`ArithmeticUtils`) |

## What was asked

There is one request for all seven cases ([`request.json`](../../verification/setups/proof-01-arithmetic/request.json)):

- **Revisions:** both sides (`parent` and `fix`) of all seven pairs by full 40-character commit id, with the pull request named beside each case.
- **One task per case from the task template (`landed-tests`) with `runtime: true`:** builds original artifacts on both sides, executes the landed test classes (`tests-run`), records class inventories (`artifacts-fix.json`, `artifacts-parent.json`), and captures ordered runtime classpaths so the domain agent can build callers with `python3 jobs/classpath.py write RECEIPT --module MODULE`.
- **Toolchain:** Temurin JDK 21 (`jdk-21.0.13-9-LTS`) and Maven 3.10.0 (`maven-3.10.0`), plus Temurin JDK 11 and JDK 17 for Avro's root POM toolchains (`A4`).
- **Where to resolve from**, in order: the S batch's local mirror (`file:///home/filip/.cache/in-the-loop/readiness-gates/s-full-mirror/`), Maven Central (`https://repo.maven.apache.org/maven2/`), and Sonatype Central snapshots (`https://central.sonatype.com/repository/maven-snapshots/`).
- **Keys:** the key folder retained on this machine (`~/.cache/in-the-loop/spring-java-data/keys`), which includes GitHub's `web-flow.gpg`, `apache-commons-KEYS`, and `allowed_signers`.

## What was decided

The judgment calls are recorded via `jobs/setup.py judge` and listed in `## Setup record` below.
