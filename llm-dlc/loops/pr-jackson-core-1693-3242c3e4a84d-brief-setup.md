# Setup: pr-jackson-core-1693-3242c3e4a84d-brief

Setup phase for [the brief](pr-jackson-core-1693-3242c3e4a84d-brief.md) (Jackson Core #1693, who closes a File or
Path input, and returns the buffer recycler, when parser construction fails), through `/run-setup`.

## What was asked

The brief names an existing setup request, `verification/setups/pr-jackson-core-1693-3242c3e4a84d/request.json`,
with its immutable pair (parent `0bbc66d7d41a0f92f59316b4367fce3b94dca398`, fix
`67f2d5fea86c02ef951f1513e29c1c579419de46`) and an empty task list. That request was kept and completed (J1–J6):

- the source is this machine's bare mirror `~/.cache/in-the-loop/git-mirrors/jackson-core.git`, which holds both
  pins (the request named a `fasterxml/` path that does not exist);
- the case `pr-1693` takes the task template (`landed-tests`, with `"runtime": true`): Maven 3.10.0 on this
  machine's JDK 21.0.13+9 and the build profile's `PackageVersion` setting; it builds both pins and runs the landed
  `FailedParserConstructionCloseTest` at the level `tests-run`;
- both pins' parent, `tools.jackson:jackson-base:3.1.7-SNAPSHOT`, is rebuilt from FasterXML/jackson-bom, branch
  `3.1`, from the start (task `rebuilt-inputs`): 3.1.7 was released 2026-09-21 and an earlier setup
  (java-pr-project-depth, #1695) already saw that coordinate answer 404 everywhere. The parent is a reconstruction;
- a third task, `caller-runtime` at `builds`, runs the same template step under the name the registered plan's
  route uses (`setupTask: caller-runtime`, observation JDK 21): each pin's jackson-core JAR and runtime closure for
  the ten public-API observations Q1–Q10;
- `routingIndex` names the generation's routing index by its SHA-256 (decision `build-proof`, one position), so no
  `routingSubject`;
- `resolveFrom`: the local S mirror, Maven Central, then Central's snapshot repository (the Jackson profile's).

No earlier receipt covers this pair; EW-1 and the #1695 writer caller are caller-side source files and need no setup.

## Progress

- Pin job `20261203-223929-pr-jackson-core-1693-pin-c2d79dab` submitted (batch
  `pr-jackson-core-1693-3242c3e4a84d-pin`); it also brings the jackson-bom mirror's `3.1` branch up to date and
  chooses the rebuild's revision. Then: lock, `tasks` (the rebuild alone), and `tasks` again for `landed-tests` and
  `caller-runtime` on the kept tree.
- The pin job passed (its result is in the default line's commit `ksotymsnvtnt`). The input lock is `pinned`, seven
  entries, no problems: both jackson-core revisions (the parent's signature missing, the fix's signed by key
  `B5690EEEBB952194`, which is not among the batch's keys, so both are pinned by their ids alone), JDK 21.0.13+9,
  Maven 3.10.0, and jackson-bom `113f6a1c10d68bc7d5c68e3f32e460fb9ed3059d`, chosen by the pin job's rule (the last
  commit on `3.1` at or before the fix whose root POM states `3.1.7-SNAPSHOT`).
- `tasks` wrote the rebuild alone (operation `dc1073f2d691`, job
  `20261203-223929-pr-jackson-core-1693-pr-1693-rebuilt-inpu-fdf6992b`, batch
  `pr-jackson-core-1693-3242c3e4a84d`); `landed-tests` and `caller-runtime` wait for its receipt. VF-108 (the
  domain gate looks the plan's task up by its exact name) confirms keeping `caller-runtime` as a task of its own.
- The rebuild passed: readiness `dc1073f2d691` is `ready` at `builds`, proved with no network (its result is in
  the default line's commit `d80768ac7d36`, resolution job `20261204-070134-resolve-dc1073f2d691-pr-1693-rebuild-its`).
  `jackson-base 3.1.7-SNAPSHOT` is therefore a reconstruction from jackson-bom `113f6a1c10d6`. `tasks` then wrote
  `landed-tests` (operation `ce697eca8d95`, `tests-run`, job `…landed-tests-2e0576f6`) and `caller-runtime`
  (operation `ff3dd36589f0`, `builds`, job `…caller-runti-c43c5842`), both reading the kept tree; same batch.
