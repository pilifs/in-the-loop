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
- The deployment files each real-world case's `runtime.json` names were read on 2026-11-29 and all match their
  recorded digests. They are not pinned again in the lock. The case readers check them on every run.
