# Setup: From a Java PR link to a formal proof

The setup phase of [`in-the-loop-project-pr-proof-workflow-brief.md`](in-the-loop-project-pr-proof-workflow-brief.md),
done through `/run-setup` (`jobs/setup.py`). Request, task script, lock and record:
[`verification/setups/pr-proof-workflow/`](../../verification/setups/pr-proof-workflow/).

## What was asked

The brief is a Brief Workflow run that builds the Proof Workflow. Of its four exercises, two name a pull request
whose pins are known, and these are the batch:

- **commons-io-879**, [Commons IO #879](https://github.com/apache/commons-io/pull/879): parent
  `16bcc65a493123dfc1eeba7b3943a69acf03e47c`, fix `4f1e3e564d0be5e2a01702039b1ddf3b5cea16ce` (the pins of
  `examples/338-commons-io-bom-reset`, whose historic receipts are the brief's comparison oracle). Maven 3.10.0 on
  JDK 21, as 338's captured builds ran it. One task at `tests-run`: package the jar and run the landed
  `BOMInputStreamTest`, at the fix and at the parent; the job that consumes it also lays the fix's test file over
  the parent and expects it to fail.
- **junit-5839**, [JUnit #5839](https://github.com/junit-team/junit-framework/pull/5839): parent
  `f8686f1e6482e41bd40548fd08c5340f414b968f`, fix `7e7183fe2989400b98c8ef06981ab0ae3e62d6d8` (the pins of
  `examples/586-junit-dynamic-suite-leaves`). Gradle 9.6.1 (both wrappers' distribution, run unpacked) on JDK 25
  with toolchains 17, 21, 24 and 25, the configuration the R01-R50 setup's job ran for the same pins (R49). One
  task at `tests-run`: build the eight platform and jupiter jars and run the landed `SuiteEngineTests` and
  `BeforeAndAfterSuiteTests`, at the fix and at the parent; the consumer lays the fix's test files over the parent
  and expects `SuiteEngineTests#dynamicSuite` to fail, as R49's job saw.

Both trees come from the bare mirrors on this machine, which hold both pins (the JUnit one as `refs/pins/SIDE-SHA`,
cloned depth 1 because its build runs `git rev-parse HEAD`). Dependencies go through the door: the S batch's full
mirror on this machine first, then Maven Central and the Gradle plugin portal, both on the machine's list. Each
fix and parent step also writes `artifacts-STEP.json`: the sha256 of every jar it built and of every class compiled
from the revision's changed production files, for the domain agent's original-artifact table.

## Left for the domain agent

- The **previously unworked PR** is not set up here. The brief asks for it to be chosen and recorded, with the
  reason, before any result is seen, and taken from the documented entry on an empty profile: picking it, or
  preparing it in advance, would both decide for the domain work and spoil the exercise. Its setup is the Proof
  Workflow's own, or a mid-proof `setup.py add`.
- The **project blocker and product regression** exercise starts from a receipt the project run produces, so it has
  nothing to prepare yet.
- No claims, examples, adapters or route changes: the brief's three implementation cuts are the domain work.
