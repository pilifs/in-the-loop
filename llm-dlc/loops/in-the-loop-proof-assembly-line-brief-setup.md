# Setup: The proof assembly line

The setup phase of [`in-the-loop-proof-assembly-line-brief.md`](in-the-loop-proof-assembly-line-brief.md), done
through `/run-setup` (`jobs/setup.py`). Request, lock and record:
[`verification/setups/proof-assembly-line/`](../../verification/setups/proof-assembly-line/).

## What was asked

The brief is a Brief Workflow run that changes the repository's own admission, scheduling and publication. Almost
everything it asks for runs on fixtures over the repository's own tools, which need nothing prepared. The one
outside workload with named pins is **acceptance run 2**, which replays the Spring Boot T batch's recorded
dispositions with their pins. The request is those ten pull requests, both sides of each, copied by a command
from [`verification/setups/spring-boot-t01-t10/request.json`](../../verification/setups/spring-boot-t01-t10/request.json)
and pinned again from the bare mirror on this machine (`~/.cache/in-the-loop/git-mirrors/spring-boot.git`, which
holds all twenty commits), with the same retained keys. It has **no task**: nothing is built, fetched or resolved,
and `resolveFrom` is empty (J1).

The pin job `20261201-013000-proof-assembly-line-pin-f103621d` passed: all twenty revisions are in the mirror, the
lock is pinned with no problem. One signature verified (`bf1b0f6e32a9`), eighteen are missing and one key is not
among the batch's keys, so those nineteen are pinned by their ids alone; the Gradle wrappers they name are not
pinned, since no task here runs one (J5).

## What the domain agent finds already on this machine

- **The T dispositions to replay** (J2): the first pass in
  [`verification/results/2026/11/29/index.json`](../../verification/results/2026/11/29/index.json), as at the
  baseline `84e1a5a2`. Resolutions `20261129-144748-resolve-…` passed for T04, T05 and T06 and failed for T01, T02,
  T07, T08 and T10; T03 and T09 have none there. The T batch's
  [setup record](../../verification/setups/spring-boot-t01-t10/setup-record.md) now shows all ten ready at
  `tests-run`, after repairs: T08 and T10 under new operations (`3060f30da933`, `2346e8f94aa8`, replacing
  `d309f386a818` and `0c086776ae79`), T10 after the VF-089 re-admission. Those superseded and superseding receipts
  are real material for the brief's "advance one PR head" and "late result" checks.
- **The S batch's measurements** the brief cites: [`in-the-loop-setup-as-a-tool-brief-results.md`](in-the-loop-setup-as-a-tool-brief-results.md).
- **Setups whose receipts a real mixed run (acceptance run 5) could reuse**, if the domain agent chooses them:
  [`pr-proof-workflow`](../../verification/setups/pr-proof-workflow/setup-record.md) (Commons IO #879 and JUnit
  #5839 at `tests-run`), [`pr-commons-cli-443-4dde07de0306`](../../verification/setups/pr-commons-cli-443-4dde07de0306/setup-record.md)
  (original jars at `builds`), and the T batch above. This is an inventory, not a choice (J3).

## Left for the domain agent

- **The PR list of acceptance run 5** is not chosen or prepared (J3): the run must exercise setup through the
  normal entry points under matched cache conditions, and preparing it here would turn the lane it measures into
  a cache hit. Its setup is the run's own.
- Acceptance runs 1, 3 and 4, and the serial baseline, are fixtures and need no input (J4).
- No claims, examples, adapters, scheduler or library changes: all of the brief's implementation is the domain work.

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-assembly-line/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/proof-assembly-line/request.json`, asked by the setup agent of llm-dlc/loops/in-the-loop-proof-assembly-line-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/proof-assembly-line/input-lock.json` (pinned, 21 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

Nothing.

### The judgment calls, and by whom

- J1. The batch is the ten T01-T10 Spring Boot pull requests, pinned again from the local mirror, with no task: nothing is built, fetched or resolved By the setup agent (Claude Opus 5.5): The brief changes the repository's own scheduling and publication. Its one outside workload with named pins is acceptance run 2, which replays the T batch's recorded dispositions with their pins and must attribute every submitted PR, so all ten are pinned. The replay reads recorded receipts and results; rebuilding a case would cost a Spring Boot build at both pins and produce a new disposition, not the recorded one
- J2. The dispositions acceptance run 2 replays are the first pass recorded in verification/results/2026/11/29/index.json at the baseline 84e1a5a2: resolutions passed for T04 (7c90bd1e6c48), T05 (1e015abb7d98) and T06 (f6c072aecbbf), failed for T01 (124e28c83817), T02 (f8edd86766f3), T07 (3cc3ec92999c), T08 (d309f386a818) and T10 (0c086776ae79); T03 and T09 had no resolution in that index. The T batch's setup record today shows all ten ready at tests-run after repairs, T08 and T10 under new operations (3060f30da933, 2346e8f94aa8) By the setup agent (Claude Opus 5.5): The brief's numbers (eight receipts, three passed, five failed) are those of the first pass; the later repairs, among them VF-089's re-admission of T08 and T10, are real supersessions the replay can use for its head-advance and late-result checks. Reusing these receipts, not re-running them, is what a replay of recorded outcomes is
- J3. The PR list for acceptance run 5 (the real mixed run) is not chosen or prepared here By the setup agent (Claude Opus 5.5): The brief asks that run to exercise generation, setup and proof through the normal entry points and to compare serial and pipelined handover under explicitly matched cache conditions. Choosing the list decides for the domain work, and preparing it in advance would turn the setup lane it measures into a cache hit. Its setup is the run's own (the Proof Workflow, or setup.py add mid-run); earlier setups whose receipts it may reuse are listed on the setup page
- J4. Acceptance runs 1, 3 and 4 and the serial baseline need no prepared input By the setup agent (Claude Opus 5.5): They are deterministic fixtures over the repository's own tools (a three-PR tick model, two test-cost workers, interrupted dispatch and the VF-068 freeze); the S batch's resource measurements they cite are committed in llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md
- J5. The Gradle wrapper distributions the twenty revisions name (7.6.1, 9.4.0, 9.4.1, 9.6.1, 9.7.0) are not pinned here, and nineteen revisions are pinned by their commit id alone (eighteen unsigned, one, 5d49889bfde4, signed with a key that is not among the batch's keys and was not looked up); only bf1b0f6e32a9's signature verified By the setup agent (Claude Opus 5.5): This setup asks no task, so nothing here runs a wrapper or a build, and adding the wrappers as tools would pin what no step uses. Acceptance run 2 replays recorded receipts, whose own operations pinned what they ran. A domain agent that rebuilds a T case, or proves one, sets that task up through setup.py add, which then pins its wrapper (wrapperOf) and its JDK

### What a domain agent may and may not rely on

**May rely on:**

- revision `bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a` of spring-boot: in the mirror, and its signature verifies (GitHub <noreply@github.com>).
- The batch is the ten T01-T10 Spring Boot pull requests, pinned again from the local mirror, with no task: nothing is built, fetched or resolved (the setup agent (Claude Opus 5.5): The brief changes the repository's own scheduling and publication. Its one outside workload with named pins is acceptance run 2, which replays the T batch's recorded dispositions with their pins and must attribute every submitted PR, so all ten are pinned. The replay reads recorded receipts and results; rebuilding a case would cost a Spring Boot build at both pins and produce a new disposition, not the recorded one)
- The dispositions acceptance run 2 replays are the first pass recorded in verification/results/2026/11/29/index.json at the baseline 84e1a5a2: resolutions passed for T04 (7c90bd1e6c48), T05 (1e015abb7d98) and T06 (f6c072aecbbf), failed for T01 (124e28c83817), T02 (f8edd86766f3), T07 (3cc3ec92999c), T08 (d309f386a818) and T10 (0c086776ae79); T03 and T09 had no resolution in that index. The T batch's setup record today shows all ten ready at tests-run after repairs, T08 and T10 under new operations (3060f30da933, 2346e8f94aa8) (the setup agent (Claude Opus 5.5): The brief's numbers (eight receipts, three passed, five failed) are those of the first pass; the later repairs, among them VF-089's re-admission of T08 and T10, are real supersessions the replay can use for its head-advance and late-result checks. Reusing these receipts, not re-running them, is what a replay of recorded outcomes is)
- Acceptance runs 1, 3 and 4 and the serial baseline need no prepared input (the setup agent (Claude Opus 5.5): They are deterministic fixtures over the repository's own tools (a three-PR tick model, two test-cost workers, interrupted dispatch and the VF-068 freeze); the S batch's resource measurements they cite are committed in llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md)

**May not rely on:**

- revision `bf1b0f6e32a91f2e56c8f6ea6a8aabae0bfe889a` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `bd663c155165ee58550ce67c93d1cff287a712a5` of spring-boot is pinned by its id alone: its signature is missing.
- revision `bd663c155165ee58550ce67c93d1cff287a712a5` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `39bc9e91db80fe14e0f3160a730fc68b69fd974b` of spring-boot is pinned by its id alone: its signature is missing.
- revision `39bc9e91db80fe14e0f3160a730fc68b69fd974b` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `e7741bf1522ee61298b28d9214cbc38a0a168956` of spring-boot is pinned by its id alone: its signature is missing.
- revision `e7741bf1522ee61298b28d9214cbc38a0a168956` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `e328ca98c0ece764a30123891094ec5a6fb0e348` of spring-boot is pinned by its id alone: its signature is missing.
- revision `e328ca98c0ece764a30123891094ec5a6fb0e348` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `c44336780d964f2ba03dc6b97f5e866970232891` of spring-boot is pinned by its id alone: its signature is missing.
- revision `c44336780d964f2ba03dc6b97f5e866970232891` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `1dab448cc973b36e53ea967a735e60cf40ba71a6` of spring-boot is pinned by its id alone: its signature is missing.
- revision `1dab448cc973b36e53ea967a735e60cf40ba71a6` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `924d10733e3c084ff0b7c97856d20d1259415ae8` of spring-boot is pinned by its id alone: its signature is missing.
- revision `924d10733e3c084ff0b7c97856d20d1259415ae8` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `87cacdaabd38be0b8c0bc4a9809fbea35c9e48f8` of spring-boot is pinned by its id alone: its signature is missing.
- revision `87cacdaabd38be0b8c0bc4a9809fbea35c9e48f8` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `a2869a0c6b38b37bc15a84a2388013ef68599986` of spring-boot is pinned by its id alone: its signature is missing.
- revision `a2869a0c6b38b37bc15a84a2388013ef68599986` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.7.0-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `6644a6cbff48265ecf8d25ca10b87d8b3e013e5c` of spring-boot is pinned by its id alone: its signature is missing.
- revision `6644a6cbff48265ecf8d25ca10b87d8b3e013e5c` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `6d28fc10f9386a039d6dbfe14ba8a240456abd93` of spring-boot is pinned by its id alone: its signature is missing.
- revision `6d28fc10f9386a039d6dbfe14ba8a240456abd93` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `52e0d7e2338c29b9a14d97bcd509888ffeeed7a7` of spring-boot is pinned by its id alone: its signature is missing.
- revision `52e0d7e2338c29b9a14d97bcd509888ffeeed7a7` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `1e58a6e711e46dfefbe2fdff53f8d4c59ae88690` of spring-boot is pinned by its id alone: its signature is missing.
- revision `1e58a6e711e46dfefbe2fdff53f8d4c59ae88690` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.4.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `5d49889bfde45ec0cf1d73b96ae61096add9dae7` of spring-boot is pinned by its id alone: its signature is not checked (its key is not among the batch's keys, and no key is looked up outside; key `828AFD0254A84974`).
- revision `5d49889bfde45ec0cf1d73b96ae61096add9dae7` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-7.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `d4980ea9931c6f48641dd0316d1b1737a50a4a7a` of spring-boot is pinned by its id alone: its signature is missing.
- revision `d4980ea9931c6f48641dd0316d1b1737a50a4a7a` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-7.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `42e725db10c06054db8960b587e891fea0add6ae` of spring-boot is pinned by its id alone: its signature is missing.
- revision `42e725db10c06054db8960b587e891fea0add6ae` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `9d472e84717a1eb22843f694a61081e1ebf3e334` of spring-boot is pinned by its id alone: its signature is missing.
- revision `9d472e84717a1eb22843f694a61081e1ebf3e334` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `ccf6767e00f63475292a142fb74ccd8c479ab406` of spring-boot is pinned by its id alone: its signature is missing.
- revision `ccf6767e00f63475292a142fb74ccd8c479ab406` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- revision `c539367ea2e7cad05519627205615d00058d07bb` of spring-boot is pinned by its id alone: its signature is missing.
- revision `c539367ea2e7cad05519627205615d00058d07bb` of spring-boot: its Gradle wrapper names `https://services.gradle.org/distributions/gradle-9.6.1-bin.zip`, which neither the build nor the lock pins: a task that lets the wrapper run takes whatever it is given (name the distribution as a tool with `wrapperOf`).
- The PR list for acceptance run 5 (the real mixed run) is not chosen or prepared here (the setup agent (Claude Opus 5.5): The brief asks that run to exercise generation, setup and proof through the normal entry points and to compare serial and pipelined handover under explicitly matched cache conditions. Choosing the list decides for the domain work, and preparing it in advance would turn the setup lane it measures into a cache hit. Its setup is the run's own (the Proof Workflow, or setup.py add mid-run); earlier setups whose receipts it may reuse are listed on the setup page)
- The Gradle wrapper distributions the twenty revisions name (7.6.1, 9.4.0, 9.4.1, 9.6.1, 9.7.0) are not pinned here, and nineteen revisions are pinned by their commit id alone (eighteen unsigned, one, 5d49889bfde4, signed with a key that is not among the batch's keys and was not looked up); only bf1b0f6e32a9's signature verified (the setup agent (Claude Opus 5.5): This setup asks no task, so nothing here runs a wrapper or a build, and adding the wrappers as tools would pin what no step uses. Acceptance run 2 replays recorded receipts, whose own operations pinned what they ran. A domain agent that rebuilds a T case, or proves one, sets that task up through setup.py add, which then pins its wrapper (wrapperOf) and its JDK)
