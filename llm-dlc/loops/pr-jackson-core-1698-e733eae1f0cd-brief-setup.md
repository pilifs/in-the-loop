# Setup: pr-jackson-core-1698-e733eae1f0cd-brief

Setup phase for [the brief](pr-jackson-core-1698-e733eae1f0cd-brief.md) (Jackson Core #1698, bounded error-token
text and exact short-token spelling in `UTF8DataInputJsonParser`), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-jackson-core-1698-e733eae1f0cd/request.json`,
with its immutable pair (parent `e7acd64cc99bd346704423dc2bfea1ab0a08ddff`, fix
`211cf2c5d91abbec38067f37efc1363cd4e88ee3`) and an empty task list. That request was kept and completed:

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`, which already holds
  both pins (the request named a `fasterxml/` path that does not exist);
- the case `pr-1698` takes the task template (`landed-tests`, with `"runtime": true`): Maven 3.10.0 on this machine's
  JDK 21.0.13+9, the build profile's `PackageVersion` template setting; it builds both pins and runs the landed test
  classes (`ErrorReportConfigurationTest`, `ParserErrorHandlingTest`) at the level `tests-run`;
- a second task, `caller-runtime` at `builds`, runs the same template step on the same spec under the name the
  registered plan's route uses (`setupTask: caller-runtime`, observation JDK 21): its `artifacts-*.json` give each
  pin's jackson-core JAR and runtime closure for the seven public-API observations;
- `routingIndex` names the generation's routing index by its SHA-256 (decision `build-proof`, one position), so no
  `routingSubject`;
- `resolveFrom`: the local S mirror, Maven Central, then Central's snapshot repository, which the Jackson profile
  names for the `jackson-base:2.18.11-SNAPSHOT` parent. All on the runner's list.

No earlier receipt covers this pair; EW-1 is a caller-side source file and needs no setup.

## Progress

- Pin job `20261203-223850-pr-jackson-core-1698-pin-47c57711` passed; the input lock is `pinned` with no problems
  (both revisions in the mirror by id, no signature to check; the JDK and Maven trees by their digests).
- The operation's shared base is the empty `/usr/share/base-files` (no earlier campaign's cache), as the other
  template setups use; the case was expanded again for it.
- Task jobs submitted (batch `pr-jackson-core-1698-e733eae1f0cd`): `landed-tests` (operation `8d05196e18d3`, tests-run)
  and `caller-runtime` (operation `c46c024ed5e0`, builds), each waiting for its resolution.
- If the resolution is withheld because `jackson-base:2.18.11-SNAPSHOT` is no longer served (2.18.11 was released
  2026-09-20), the next step is a rebuild of it from the `jackson-bom` mirror (skill step 4), before any fallback.
