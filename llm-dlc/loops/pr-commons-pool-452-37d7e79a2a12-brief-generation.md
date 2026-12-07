# Commons Pool #452 brief generation

| Input position | Pull request | State | Deliverables |
|---|---|---|---|
| 1 of 1 | [apache/commons-pool#452](https://github.com/apache/commons-pool/pull/452) | written | [Brief](pr-commons-pool-452-37d7e79a2a12-brief.md) · [Routing](pr-commons-pool-452-37d7e79a2a12-brief.routing.json) · [Lookup](pr-commons-pool-452-37d7e79a2a12-brief.earlier-work.json) · [Plan](../../verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/plan.json) |

## Checks at authoring time

- Read the handoff, URL list, comparison and frozen routing. Gave the classifier the ordered one-record array for the PR with before `baa9891e9d05664481684c91ca087142c71bfa62` and after `e2c3d1f7eefb972c554138867b69e7b43295ae97`. The complete three-file result agrees with the comparison’s decision digest `bce0e772fe30dfb34ea1d17e8178194a02da7504ff52deb0f6396344516192d6`. The upstream submitted commit `35f3b638af64970beb664c4cf6093dde7bcd4579` has the same parent and tree `7cc273761d7e16c99cc8514fe47bd050c862bc41` as the landing, verified from GitHub commit metadata and the local mirror.
- Read the three pinned changes, both implementations, the added tests, the FIFO/LIFO and factory contracts, and the reporting POM. The aggregate difference was kept at `~/.cache/in-the-loop/agent-tmp/8e09457e-4123-4e53-a36e-e9956218a5e6/pool452-complete.diff`, SHA-256 `a3636f006804d776c36a8e3cfe6d0640f7f734fd1fa4110bb22582ee6d1896d5`. The POM names the changed XML as input to the changes report. The brief proposes a source-scoped consumer correction for that one row and names its frozen predecessor.
- Ran `earlier_work.py` with the same pins. Accepted the sole proposal, EW-1, after reading example 414’s ordinary factory and borrow observer, its earlier results and the current setup. The current case has a ready two-pin runtime and no prior review. Read the project card and its frozen concurrency registration.
- Checked PR #452 and POOL-425, POOL-426, POOL-427 and POOL-413. The PR discussion identifies the outer monitor as a regression and distinguishes the two-return race. Confirmed the subsequent removal at `8f46cde7835d29eaeae3b2c77488d9ccf5101f3c`. The landed class digests and prepared JDK come from the recorded setup outputs. The native tests ran 104 on the parent and 109 on the landing. On the parent, the landed tests observed zero and one where the negative-limit histories expected one and four. The ten-thread test passed in that same run. [Historical test output](../../verification/results/2026/12/06/20261206-023956-concurrency-transfer-t1-commons-pool-452-6ef17bc8/logs/3-transplant.log)
- Checked the final brief against the handoff, the input list and lookup. Verified the plan with `project_evidence.registered_plan`, the local links and cross-file agreement on pins, routing, claim IDs, controls, falsifiers, setup and the exact reuse-reporting sentence. `case_material.py check` reports no findings. The changed-file selector selects no tests. All new behavioral outcomes are predictions from source and existing records. Authoring ran no product build, tests, probe or verification job.

## Four-rule counts

| Item | Count and scope |
|---|---|
| Variation rows | 1, a reversal of the lead actor with every other input fixed (T1.2). |
| Orders left open | 1, which actor wins unconstrained monitor acquisition in T1.12. All specified FIFO/LIFO output orders are checked. |
| Observations needing more than plain pool calls | 6 of 11 finite histories. T1.1, T1.2 and T1.6 use callback gates and positive evidence of contention. T1.9 needs a controlled interleaving inside the original return path. T1.7 and T1.11 read monitor ownership through the JDK. T1.12 is one additional exhaustive proof obligation, making 7 of 12 rows if it is counted. No product observation requires an external service or a child process as part of the caller scenario. |
| Remaining defect rows | 3. T1.7 predicts a newly held monitor during creation. T1.8 and T1.9 predict excess idle objects on both pins after a nested return and two overlapping returns, respectively. |

## Open evidence

Original-JVM readbacks for the new histories, the return-path schedule point, monitor acquisition frames, exhaustive SC coverage on the landed class and a same-route parent witness with its original replay remain for verification. The frozen library’s support for reentry, atomic counters and the deque is unresolved. The production route, both revision IDs and the setup inputs are established. All input positions are accounted for.
