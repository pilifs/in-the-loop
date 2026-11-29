# Setup for the preservation and unexamined bytecode brief

Setup for [`in-the-loop-preservation-and-unexamined-bytecode-brief.md`](in-the-loop-preservation-and-unexamined-bytecode-brief.md),
done through `/run-setup` (`jobs/setup.py`) by a setup session (Claude Opus 5.5) on 2026-11-29. The request is
[`verification/setups/preservation-bytecode/request.json`](../../verification/setups/preservation-bytecode/request.json),
and its task script is [`case_task.sh`](../../verification/setups/preservation-bytecode/case_task.sh) beside it.

## What was asked, and why

Most of the brief runs on what the repository already holds. The constructed examples (007, 008, 016, 144, 197, 314,
318, 322, 324), the shop fixture and the committed plans and receipts (Petclinic's plan, Wire's summary, the Log4j
first ranking) are in the checkout, and nothing outside it is needed to build or replay them. The setup asks for
what is outside:

- **The five real-world cases** (451 libgdx #7278, 457 spring-framework #37322, 538 eclipse-collections #1786, 539
  commons-collections #688, 551 fastutil #384): their pins, as their `comparison.json` gives them, and one task
  each at the level `tests-run`, the landed regression at both pins. Step `fix` runs the landed test class at the fix
  and must pass. Step `parent` lays the fix's changed test files over the parent's tree and runs them: the task's
  `tests.failing` names the tests expected to fail there, and the receipt holds the parent's failures to that list.
  This is the evidence the brief asks for when it says to keep which revision contained the defect (538, 539) and
  to attribute a failure to the PR only with matching parent evidence (451).
- **The Wire pins** (retrofit `b8d593cf…` and `577716be…`, the ones `wire_matrix.py` checks its checkouts against)
  and **the Log4j pins** (logging-log4j2 #1173, parent `e325de9a…`, fix `7107cd65…`, the ones the saved first ranking
  binds). These are pinned only, with no task. Their deployments were built by earlier campaigns and the brief's
  figures are replays of those deployments, which is the domain work.
- **The toolchain**: the sdkman Temurins 8, 11, 17, 21 and 25, Maven 3.10.0, Ant 1.10.15 (with its archive and
  the publisher's sha512 the R campaign kept), and Gradle 8.4 and 9.8.0 as the wrapper distributions of libgdx's and
  spring-framework's fix pins (archives and the publisher's sha256 kept by the M and N campaigns).
- **Where to resolve from**: each case's base is the cache of the campaign that first set it up (R01–R50 for 538,
  539 and 551; M01–M10 for 451; N01–N05 for 457), laid without its worktrees, builds, logs and scripts. Its Maven
  repository or Gradle file store is served by the door as held. Beyond that, Maven Central and the Gradle Plugin
  Portal, which the runner allows. Every tree comes from the bare mirror on this machine by commit id.

## Decisions

Each is recorded with `setup.py judge` and appears in the record's fourth section.

- Not set up: Petclinic. The brief's Petclinic figures come from the committed plan, including "unavailable from
  this run" for the changed-method denominator. A fresh inventory would need a spring-petclinic mirror, which this
  machine does not have and could only clone from GitHub, which is not an allowed source.
- Not set up as a task: 457's MySQL 9.1.0 sidecar. A readiness task runs with an empty `/run` and reaches no
  container engine, so the authentic MySQL rerun is a job of the domain work's own. The image the N05 setup pinned
  (`mysql@sha256:0255b469f0135a0236d672d60e3154ae2f4538b146744966d96440318cc822c6`) is in the local Docker.
- The keys are the S batch's retained folder (GitHub's web-flow key among them). The first pin job found every
  revision in its mirror and no signature that failed: eight revisions (both pins of 538, 451 and 457, and the
  fix pins of 539 and 551) verify by GitHub's web-flow key; commons-collections' parent is signed by a key outside the folder (recorded as
  not checked, which does not block); fastutil's parent and the Wire and Log4j revisions carry no signature, and
  are pinned by their ids alone. The lock and the record below give each as the pin job found it.
- The first pin job was blocked by one fault of the request's own: Ant's kept publisher checksum is a sha512, and
  the request did not say so. It now names that sha512, and the second pin job
  (`20261129-024500-preservation-bytecod-pin-0da53727`) passed: the lock is pinned, 30 entries, no problems.
- The first resolution of all five landed-test tasks was withheld by a second fault of the request's own, before
  any build: `case_task.sh` did not parse under bash 5.3. An apostrophe in the message of `${PRESERVATION_BASE:?…}`
  on line 21 opened a quote, and bash reported it at line 107. Only that message changed, so each task's steps,
  base and reads are as before. Each operation keeps its key (`setup.py tasks` writes the same files), and each is
  resolved again with `python3 jobs/pipeline.py resolve KEY --again`. Until then the record below gives all five as withheld.
- The deployment files each real-world case's `runtime.json` names were read on 2026-11-29 and all match their
  recorded digests. They are not pinned again in the lock. The case readers check them on every run.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/preservation-bytecode/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- 538: landed-tests at `tests-run` (fix `4af700cda608e6817d7d17ab340b91442278cf14`, parent `3b3c55a47406ca11ece6c077b96c9564f73dfc53`), https://github.com/eclipse-collections/eclipse-collections/pull/1786
- 539: landed-tests at `tests-run` (fix `ca83f8699e10403be6987b92fb1a877743df8262`, parent `dad2ff61e516a601da8179708959263e38af8d68`), https://github.com/apache/commons-collections/pull/688
- 551: landed-tests at `tests-run` (fix `cbf3c2ec706d16c56e6896b13ef0b5361be981c8`, parent `a3d44187dca3deb185455274bb877703f2f541fe`), https://github.com/vigna/fastutil/pull/384
- 451: landed-tests at `tests-run` (fix `7bed7d3666d3b343aebeb1c3f733eae63380dd10`, parent `0de4d893abc4d02d8e1bf949edda4a9d5c547e18`), https://github.com/libgdx/libgdx/pull/7278
- 457: landed-tests at `tests-run` (fix `f96403da2a821f9b8281161847e32a1c4e35e470`, parent `eb9928f993fc650ba92a833ecfd28194c28afd3e`), https://github.com/spring-projects/spring-framework/pull/37322
- Resolved from, in order: `https://repo.maven.apache.org/maven2/`, `https://plugins.gradle.org/m2/`.
- The request is `verification/setups/preservation-bytecode/request.json`, asked by the setup agent of llm-dlc/loops/in-the-loop-preservation-and-unexamined-bytecode-brief.md, following the /run-setup skill's steps; the input lock is `verification/setups/preservation-bytecode/input-lock.json` (pinned, 30 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- 538: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 2 offline and named nothing it lacks: ax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")' --- parent verification/setups/preservation-bytecode/case_task.sh: line 107: syntax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")'
- 539: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 2 offline and named nothing it lacks: ax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")' --- parent verification/setups/preservation-bytecode/case_task.sh: line 107: syntax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")'
- 551: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 2 offline and named nothing it lacks: ax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")' --- parent verification/setups/preservation-bytecode/case_task.sh: line 107: syntax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")'
- 451: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 2 offline and named nothing it lacks: ax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")' --- parent verification/setups/preservation-bytecode/case_task.sh: line 107: syntax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")'
- 457: landed-tests at `tests-run`: withheld at the consumer stage (undiagnosed): step fix exited 2 offline and named nothing it lacks: ax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")' --- parent verification/setups/preservation-bytecode/case_task.sh: line 107: syntax error near unexpected token `(' verification/setups/preservation-bytecode/case_task.sh: line 107: ` failing.append(f"{t.get('classname')}.{t.get('name')}")'

### The judgment calls, and by whom

- Ask for tests-run tasks only for the five real-world cases (451, 457, 538, 539, 551): the fix's landed test class at the fix, and the fix's changed test files laid over the parent, with the parent's expected failures named in tests.failing By the setup agent (Claude Opus 5.5): The brief asks to keep which revision contained the defect (538, 539) and to attribute a failure to the PR only with matching parent evidence (451); the landed regression at both pins is that evidence. The constructed examples, the shop fixture and the committed plans need nothing from outside the checkout.
- Build configuration: each case as its first campaign built it (R01: code generator installed first, then the map and bimap tests of unit-tests and unit-tests-java8 on Maven 3.10.0 and JDK 17; R02: IndexedCollectionTest; R14: make sources, Ant on JDK 17, the landed class by Ant's junit task; M09: Gradle 8.4 on JDK 17, :gdx alone with --configure-on-demand; N05: Gradle 9.8.0 on JDK 25 with toolchains 17 and 25), behind a door over that campaign's own dependency cache By the setup agent (Claude Opus 5.5): These configurations ran at both pins in the R, M and N setups (logs and job 20261125-225459 recorded there), so the task asks for nothing new. Each tree is taken from the bare mirror by commit id, and the bases leave out the earlier worktrees, builds and the projects' own installed modules.
- wire: Pin Retrofit's Wire revisions (b8d593cf, 577716be) with no task By the setup agent (Claude Opus 5.5): wire_matrix.py replays the deployments the change-verification setup built in ~/.cache/in-the-loop/change-verification and checks their checkouts against these commits itself; the replay is the brief's measurement, not setup.
- log4j: Pin the Log4j #1173 revisions the saved first ranking binds, with no task By the setup agent (Claude Opus 5.5): The audit fixture reproduces counts from verification/classpath-entry-discovery/log4j-first-ranking.json and the two log4j-core jars of ~/.cache/in-the-loop/organic-composition-ff, both on this machine; the brief names no Log4j regression to run.
- Do not set up Spring Petclinic By the setup agent (Claude Opus 5.5): The brief's Petclinic figures come from the committed plan, including 'unavailable from this run' for the changed-method denominator; a fresh inventory is optional, and this machine has no spring-petclinic mirror and may not clone one from GitHub (not an allowed source).
- 457: Leave 457's MySQL 9.1.0 sidecar out of the readiness tasks By the setup agent (Claude Opus 5.5): A readiness task runs with an empty /run and reaches no container engine; the authentic MySQL rerun is the domain work's own job. The image the N05 setup pinned (mysql@sha256:0255b469f0135a0236d672d60e3154ae2f4538b146744966d96440318cc822c6) is in the local Docker.
- Keys: the S batch's retained folder (~/.cache/in-the-loop/spring-boot-pr-links-s01-s50/keys, with GitHub's web-flow key) By the setup agent (Claude Opus 5.5): Five of the six real-world fix pins are signed, most by GitHub's merge key; a signer not in the folder is recorded as not checked and does not block, and no key is looked up anywhere else.
- Do not pin the real-world deployments again in the lock By the setup agent (Claude Opus 5.5): Every file the runtime.json of 451, 457, 538, 539 and 551 names was read on 2026-11-29 and matches its recorded sha256; the case readers check those digests on each run.
- Correction to the keys judgment: all five real-world fix pins carry a signature and the Wire pin carries none; which key signed each is what the pin job reports, not something this setup checked By the setup agent (Claude Opus 5.5): The earlier line said five of six and 'most by GitHub's merge key', which went beyond what was read (a gpgsig header on each commit, nothing about its signer).
- Put right the fault that withheld all five landed-test readinesses (8f5a7287 538, d9150ed9 539, 99db8b01 551, 23afc523 451, c6e24085 457) and have them resolved again with the same operations, not new tasks By the setup agent (Claude Opus 5.5): Each first resolution (20261129-025742-resolve-…) was withheld at the consumer stage as undiagnosed: both steps exited 2 before any build, because case_task.sh did not parse under bash 5.3 (an apostrophe in the message of ${PRESERVATION_BASE:?…} on line 21 opened a quote, which bash reported at line 107). That is the request's own fault, not the cases' or the inputs'. Only the message text changed, so no task's steps, base or reads changed and each operation keeps its key; bash -n now passes. Nothing was fetched for these, so nothing is to be asked again: `python3 jobs/pipeline.py resolve KEY --again`, run by whoever keeps the queue, resolves each.

### What a domain agent may and may not rely on

**May rely on:**

- revision `4af700cda608e6817d7d17ab340b91442278cf14` of eclipse-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `3b3c55a47406ca11ece6c077b96c9564f73dfc53` of eclipse-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `ca83f8699e10403be6987b92fb1a877743df8262` of commons-collections: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `cbf3c2ec706d16c56e6896b13ef0b5361be981c8` of fastutil: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `7bed7d3666d3b343aebeb1c3f733eae63380dd10` of libgdx: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `0de4d893abc4d02d8e1bf949edda4a9d5c547e18` of libgdx: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `f96403da2a821f9b8281161847e32a1c4e35e470` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- revision `eb9928f993fc650ba92a833ecfd28194c28afd3e` of spring-framework: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- Ask for tests-run tasks only for the five real-world cases (451, 457, 538, 539, 551): the fix's landed test class at the fix, and the fix's changed test files laid over the parent, with the parent's expected failures named in tests.failing (the setup agent (Claude Opus 5.5): The brief asks to keep which revision contained the defect (538, 539) and to attribute a failure to the PR only with matching parent evidence (451); the landed regression at both pins is that evidence. The constructed examples, the shop fixture and the committed plans need nothing from outside the checkout.)
- Do not pin the real-world deployments again in the lock (the setup agent (Claude Opus 5.5): Every file the runtime.json of 451, 457, 538, 539 and 551 names was read on 2026-11-29 and matches its recorded sha256; the case readers check those digests on each run.)

**May not rely on:**

- 538 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- 539 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- 551 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- 451 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- 457 landed-tests: no readiness at `tests-run` (withheld at the consumer stage, undiagnosed).
- revision `dad2ff61e516a601da8179708959263e38af8d68` of commons-collections is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `530AA5F25C25011F`).
- revision `a3d44187dca3deb185455274bb877703f2f541fe` of fastutil is pinned by its id alone: its signature is missing.
- revision `b8d593cf029652eb682434c0217ad92b5cbb005e` of retrofit is pinned by its id alone: its signature is missing.
- revision `577716be23b960fe24b31b1edcdf6b01e88a692e` of retrofit is pinned by its id alone: its signature is missing.
- revision `7107cd655380d81dea72df930a832e598173971e` of logging-log4j2 is pinned by its id alone: its signature is missing.
- revision `e325de9abf771a4501bae7cd7910fcbce31f5663` of logging-log4j2 is pinned by its id alone: its signature is missing.
- Do not set up Spring Petclinic (the setup agent (Claude Opus 5.5): The brief's Petclinic figures come from the committed plan, including 'unavailable from this run' for the changed-method denominator; a fresh inventory is optional, and this machine has no spring-petclinic mirror and may not clone one from GitHub (not an allowed source).)
- 457: Leave 457's MySQL 9.1.0 sidecar out of the readiness tasks (the setup agent (Claude Opus 5.5): A readiness task runs with an empty /run and reaches no container engine; the authentic MySQL rerun is the domain work's own job. The image the N05 setup pinned (mysql@sha256:0255b469f0135a0236d672d60e3154ae2f4538b146744966d96440318cc822c6) is in the local Docker.)
