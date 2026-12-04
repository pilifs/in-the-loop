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
- Both resolutions were withheld at `fetch`, `absent`: `jackson-base-2.18.11-SNAPSHOT.pom` is served by none of
  the three repositories (the S mirror, Central, Central's snapshots); 2.18.11 was released 2026-09-20.
- Skill step 4 (J6): the case now rebuilds `jackson-bom` and `jackson-base` at `2.18.11-SNAPSHOT` from
  FasterXML/jackson-bom, branch `2.18`, by the one rule (last commit at or before the fix's commit time stating
  that version). Its own parent, `jackson-parent:2.18.4`, is a release. `expand` added the task `rebuilt-inputs`;
  a new pin job (`20261203-223850-pr-jackson-core-1698-pin-678f6e81`) brings the mirror's `2.18` branch up to date
  and chooses the revision. Then: lock, `tasks` (the rebuild alone), and `tasks` again for `landed-tests` and
  `caller-runtime` on the kept tree. The parent is then a reconstruction, and every record says so.
- The pin job `…-pin-678f6e81` passed; the lock is `pinned`, 7 entries, no problems. By the rule it chose jackson-bom
  `51eb4657b141f598bb285763ac42492bd23a1da3` ("Post-release dep version bump", 2026-08-16; branch `2.18` at
  `7ef2959ba676`), unsigned and pinned by its id. The rebuild task `rebuilt-inputs` (operation `6092cf345d1c`) is
  submitted alone; `landed-tests` and `caller-runtime` wait for its receipt, then `tasks` runs again.
- `rebuilt-inputs` (operation `6092cf345d1c`) is ready: a kept tree of 2 files (`6fed3c72…`), the POMs of
  `jackson-bom` and `jackson-base` at `51eb4657`, a reconstruction. `tasks` then wrote `landed-tests` (operation
  `dfb77acf7b3f`, tests-run) and `caller-runtime` (operation `1945dec9ba36`, builds) reading it at their door; their
  jobs `…-landed-tests-fab60574` and `…-caller-runti-0a7d397b` supersede the two that were blocked.
