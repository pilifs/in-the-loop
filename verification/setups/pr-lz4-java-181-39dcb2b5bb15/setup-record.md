# Setup record of pr-lz4-java-181-39dcb2b5bb15

## Setup record

Written by `jobs/setup.py record` from `verification/setups/pr-lz4-java-181-39dcb2b5bb15/request.json`, its input lock and its receipts: write it again rather than edit it.

### What was asked

- pr-181: original-archives at `builds` (parent `a9c1b3a7d51115694ecee0976884f91cf9053d5a`, fix `d0106013a0e28ad9b8b70216ff8939ffceddc904`), https://github.com/lz4/lz4-java/pull/181. Asked by proof-follow-ups-2, for want of: The review requires parent and fix inventories for exactly the submitted pair. The original three-pin setup used base, mask and head and kept its archives in the ordinary result store.
- Resolved from, in order: nothing: the base alone.
- The request is `verification/setups/pr-lz4-java-181-39dcb2b5bb15/request.json`, asked by Proof Workflow; the input lock is `verification/setups/pr-lz4-java-181-39dcb2b5bb15/input-lock.json` (pinned, 4 entries).

### What is ready, at which level, by which receipt

Nothing.

### What was withheld, and why

- pr-181: original-archives at `builds`: failed: resolution job 20261213-181226-resolve-b37e72fefcc9-recover-the-ant-bui ended failed and left no receipt for readiness b37e72fefcc9
- pr-181: original-archives: withheld at the plan stage (needed-by-every-claim): the plan's task `original-archives` (`route`, `observation`) is asked for and not ready (failed: resolution job 20261213-181226-resolve-b37e72fefcc9-recover-the-ant-bui ended failed and left no receipt for readiness b37e72fefcc9): the proof stage admits no claim of the plan without it (it serves `observation`, `route`), so the setup is not complete. Make it ready, map the name to a ready task that meets the role (`setup.py map`), or revise the plan (`project_plan.py revise`)

### The judgment calls, and by whom

- J1. ~~withdrawn, replaced by J2~~ pr-181: Reuse the exact tested Ant outputs from job 20261213-100000-proof-follow-ups-lz4-pr181-lz4-pr181-27021d24, archive 20261213T123612Z-92311611e06f254c, with mask and the two f6a03a02680d releases as separate controls. By proof-follow-ups-2: The PR has no published head. A second Ant build could differ in ZIP metadata. The registered scratch allocation 3fb0e0fbb47f5eef5082177682ee06e6 holds the original bytes verified by the archive reader and the task checks each digest again. The review launcher is Temurin 21.0.13+9. The original Ant and JUnit launches used Temurin 8u512.
- J2. pr-181: Use the ordinary archive restore of 20261213T123612Z-92311611e06f254c at ~/.cache/in-the-loop/archived-inputs and the f6a03a02680d release bundle, each file bound to the digest of its collector or release receipt. Run on Temurin 21.0.13+9 and retain the Ant and JUnit provenance on 8u512. By proof-follow-ups-2: The storage router refused the scratch allocation as a job input before setup ran. The declared ordinary inputs contain the same bytes. Rebuilding the pins would needlessly change the ZIP metadata. Replaces J1.

### What a domain agent may and may not rely on

**May rely on:**

- pr-181: Use the ordinary archive restore of 20261213T123612Z-92311611e06f254c at ~/.cache/in-the-loop/archived-inputs and the f6a03a02680d release bundle, each file bound to the digest of its collector or release receipt. Run on Temurin 21.0.13+9 and retain the Ant and JUnit provenance on 8u512. (proof-follow-ups-2: The storage router refused the scratch allocation as a job input before setup ran. The declared ordinary inputs contain the same bytes. Rebuilding the pins would needlessly change the ZIP metadata.)

**May not rely on:**

- pr-181 original-archives: no readiness yet (failed).
- pr-181: the plan's task `original-archives` (`route`, `observation`) is asked for and not ready (failed: resolution job 20261213-181226-resolve-b37e72fefcc9-recover-the-ant-bui ended failed and left no receipt for readiness b37e72fefcc9): the proof stage admits no claim of the plan without it (it serves `observation`, `route`), so the setup is not complete. Make it ready, map the name to a ready task that meets the role (`setup.py map`), or revise the plan (`project_plan.py revise`).
- revision `a9c1b3a7d51115694ecee0976884f91cf9053d5a` of lz4-java is pinned by its id alone: unsigned (no signature).
- revision `d0106013a0e28ad9b8b70216ff8939ffceddc904` of lz4-java is pinned by its id alone: signed, key not held: not checked (key `7067AE298F0C655B`).
