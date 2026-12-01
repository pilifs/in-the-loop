# Setup record of proof-assembly-line

## Setup record

Written by `jobs/setup.py record` from `verification/setups/proof-assembly-line/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/proof-assembly-line/request.json`, asked by the setup agent of llm-dlc/loops/in-the-loop-proof-assembly-line-brief.md (Claude Opus 5.5), following the /run-setup skill's steps; the input lock is `verification/setups/proof-assembly-line/input-lock.json` (not composed, 0 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- the pin: no input lock has been composed: the pin job has not finished

### The judgment calls, and by whom

- J1. The batch is the ten T01-T10 Spring Boot pull requests, pinned again from the local mirror, with no task: nothing is built, fetched or resolved By the setup agent (Claude Opus 5.5): The brief changes the repository's own scheduling and publication. Its one outside workload with named pins is acceptance run 2, which replays the T batch's recorded dispositions with their pins and must attribute every submitted PR, so all ten are pinned. The replay reads recorded receipts and results; rebuilding a case would cost a Spring Boot build at both pins and produce a new disposition, not the recorded one
- J2. The dispositions acceptance run 2 replays are the first pass recorded in verification/results/2026/11/29/index.json at the baseline 84e1a5a2: resolutions passed for T04 (7c90bd1e6c48), T05 (1e015abb7d98) and T06 (f6c072aecbbf), failed for T01 (124e28c83817), T02 (f8edd86766f3), T07 (3cc3ec92999c), T08 (d309f386a818) and T10 (0c086776ae79); T03 and T09 had no resolution in that index. The T batch's setup record today shows all ten ready at tests-run after repairs, T08 and T10 under new operations (3060f30da933, 2346e8f94aa8) By the setup agent (Claude Opus 5.5): The brief's numbers (eight receipts, three passed, five failed) are those of the first pass; the later repairs, among them VF-089's re-admission of T08 and T10, are real supersessions the replay can use for its head-advance and late-result checks. Reusing these receipts, not re-running them, is what a replay of recorded outcomes is
- J3. The PR list for acceptance run 5 (the real mixed run) is not chosen or prepared here By the setup agent (Claude Opus 5.5): The brief asks that run to exercise generation, setup and proof through the normal entry points and to compare serial and pipelined handover under explicitly matched cache conditions. Choosing the list decides for the domain work, and preparing it in advance would turn the setup lane it measures into a cache hit. Its setup is the run's own (the Proof Workflow, or setup.py add mid-run); earlier setups whose receipts it may reuse are listed on the setup page
- J4. Acceptance runs 1, 3 and 4 and the serial baseline need no prepared input By the setup agent (Claude Opus 5.5): They are deterministic fixtures over the repository's own tools (a three-PR tick model, two test-cost workers, interrupted dispatch and the VF-068 freeze); the S batch's resource measurements they cite are committed in llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md

### What a domain agent may and may not rely on

**May rely on:**

- The batch is the ten T01-T10 Spring Boot pull requests, pinned again from the local mirror, with no task: nothing is built, fetched or resolved (the setup agent (Claude Opus 5.5): The brief changes the repository's own scheduling and publication. Its one outside workload with named pins is acceptance run 2, which replays the T batch's recorded dispositions with their pins and must attribute every submitted PR, so all ten are pinned. The replay reads recorded receipts and results; rebuilding a case would cost a Spring Boot build at both pins and produce a new disposition, not the recorded one)
- The dispositions acceptance run 2 replays are the first pass recorded in verification/results/2026/11/29/index.json at the baseline 84e1a5a2: resolutions passed for T04 (7c90bd1e6c48), T05 (1e015abb7d98) and T06 (f6c072aecbbf), failed for T01 (124e28c83817), T02 (f8edd86766f3), T07 (3cc3ec92999c), T08 (d309f386a818) and T10 (0c086776ae79); T03 and T09 had no resolution in that index. The T batch's setup record today shows all ten ready at tests-run after repairs, T08 and T10 under new operations (3060f30da933, 2346e8f94aa8) (the setup agent (Claude Opus 5.5): The brief's numbers (eight receipts, three passed, five failed) are those of the first pass; the later repairs, among them VF-089's re-admission of T08 and T10, are real supersessions the replay can use for its head-advance and late-result checks. Reusing these receipts, not re-running them, is what a replay of recorded outcomes is)
- Acceptance runs 1, 3 and 4 and the serial baseline need no prepared input (the setup agent (Claude Opus 5.5): They are deterministic fixtures over the repository's own tools (a three-PR tick model, two test-cost workers, interrupted dispatch and the VF-068 freeze); the S batch's resource measurements they cite are committed in llm-dlc/loops/in-the-loop-setup-as-a-tool-brief-results.md)

**May not rely on:**

- Nothing of this setup: its inputs are not pinned.
- The PR list for acceptance run 5 (the real mixed run) is not chosen or prepared here (the setup agent (Claude Opus 5.5): The brief asks that run to exercise generation, setup and proof through the normal entry points and to compare serial and pipelined handover under explicitly matched cache conditions. Choosing the list decides for the domain work, and preparing it in advance would turn the setup lane it measures into a cache hit. Its setup is the run's own (the Proof Workflow, or setup.py add mid-run); earlier setups whose receipts it may reuse are listed on the setup page)
