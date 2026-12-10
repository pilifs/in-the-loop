# Setup of pr-jackson-core-1775-0c856beed399

The setup phase of [the brief](../../verification/projects/fasterxml/jackson-core/1775/df87d1349465a6da36d6e4c8865188436e8010b3-4841eca40fcce70900cd67a87c33d103183a894c/pr-jackson-core-1775-0c856beed399-brief.md) (Jackson Core #1775, UTF-8 string bulk copy), done through `/run-setup`.

## What was asked

One request, `verification/setups/pr-jackson-core-1775-0c856beed399/request.json` (the Proof Workflow's own, case `pr-1775`, kept with its immutable pair):

- jackson-core at parent `df87d1349465a6da36d6e4c8865188436e8010b3` and fix `4841eca40fcce70900cd67a87c33d103183a894c`, from this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`.
- The task template `landed-tests` with the runtime closure kept. `expand` wrote three tasks: `landed-tests` (tests-run: `StringBulkCopy1680Test` at the fix; the parent lacks the class), `rebuilt-inputs` (builds), and `caller-runtime` (builds), the name the plan gives its route and its compile and observation roles (JDK 21, compatible).
- The parent POM `tools.jackson:jackson-base:3.3.0-SNAPSHOT` is rebuilt from jackson-bom, branch `3.3`, by the one rule: jackson-bom 3.3.0 was released three days after the fix, and no repository here holds the fix-time snapshot.
- JDK 21.0.13+9 (this machine's), Maven from the pins' wrapper (3.9.11) and 3.10.0. Resolved from the S mirror, Maven Central, then Central's snapshots (the Jackson profile).
- The routing index `pr-jackson-core-1775-0c856beed399-brief.routing.json` is recorded by its SHA-256, with no subject (the aggregate decision is build-proof).

## What was decided

The judgment calls are in the record below (J1 to J6). In short: the Proof Workflow's request was kept with the mirror path corrected; the #1693/#1698/#1825 configuration was reused; the SNAPSHOT parent is rebuilt from the start; and the standalone `jmh/` benchmark was not prepared, because no claim rests on it and throughput stays open. The domain agent can ask for it with `setup.py add`.
