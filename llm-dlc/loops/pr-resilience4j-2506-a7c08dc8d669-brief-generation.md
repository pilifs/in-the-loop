# Generation record for Resilience4j #2506

| Input | State | Handoff |
|---|---|---|
| 1 · resilience4j/resilience4j#2506 | written | [Brief with eleven claim rows](pr-resilience4j-2506-a7c08dc8d669-brief.md) · [Registered plan](../../verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/plan.json) |

## Authoring checks

- Read the handoff, the URL list, its comparison record and frozen routing. Ran `brief_queue.py classify` on the single ordered URL/before/after record before choosing claims. The generated decision matches the comparison’s `75d50259032460bc3c8cd82585e1e06c2dfe610dd290fcbeabb6f3a7b12936fe`. All 13 paths are accounted for, with six runtime, two documentation and five test paths. No routing input was missing, no audit was requested and there is no proposed correction or predecessor. [Routing](pr-resilience4j-2506-a7c08dc8d669-brief.routing.json)
- The local mirror identifies `fc5636b379e5d94247fe1ad8d7521241eb26e9ea` as the only parent of `7e3ab5252ed380b596e25240f19376a4435570b8`. The shallow mirror lacks the submitted-head object. The published PR diff and local parent-to-landed diff both give stable patch ID `bec7c394a77654ced6dedbd911b6bbe35025c065`. For the retained diffs below, the authoring session’s `$TMPDIR` was `/home/filip/.cache/in-the-loop/agent-tmp/7bf11f75-fd2c-470c-b70a-f2de5d236f54`. The local aggregate diff is `$TMPDIR/r4j2506/aggregate.diff`, SHA-256 `1d5f7f502a7c4fbb31962f167af42271857d37ae1936053d2aaedc023a32d731`. The submitted patch is `$TMPDIR/r4j2506/submitted.diff`, SHA-256 `2d9f9986d40fdf3c972d190f49aa7ee35ffffc7a8b8cd1d1a03f8c55da7790e7`. [Immutable comparison](https://github.com/resilience4j/resilience4j/compare/fc5636b379e5d94247fe1ad8d7521241eb26e9ea...7e3ab5252ed380b596e25240f19376a4435570b8)
- Read PR #2506 and issue #1592, the changed implementation, public Javadocs, test oracles and Gradle descriptors at the pins. The parent offers synchronous entry only. The landed code schedules expiry, arbitrates each pending request once and drains the queued waiters in order. The two public-call orders and the overlap after polling W1 distinguish different histories. Reading the event dispatcher, both acquisition paths, release paths and the Java 21 suppression contract supplied the three listener-failure predictions. These are source predictions. Authoring ran no product build, test, probe or proof.
- Ran `earlier_work.py` on the same list and pins. The lookup found eight evidence paths and zero shared-fixture proposals. Setup record and receipt `8907c68e197d` provide both classpaths. Job logs record 112 passing fix tests, 77 passing parent tests, and zero transplanted tests because the async API was absent at compilation. Checked class-member digests against the receipt. The two earlier reviews support the JDK choice. Examples 582 and 583 supply no semaphore fixture. [Lookup](pr-resilience4j-2506-a7c08dc8d669-brief.earlier-work.json)
- Read the X4 card and frozen registration. The plan binds the primary proof and independent permit-loss control to the same schedule route. The original and diagnostic mutant need separate receipts. The exception-propagation control in row 11 distinguishes a once-throwing listener from a listener reusing its exception in row 10.

## Open questions and final check

The first unsupported operation of the frozen checker, qualification of the actual timeout gate, the three-way schedules and the results of the callback-failure rows are open for verification. The setup receipt settles the inputs and upstream test history. It supplies no result for these claims.

The single input has one case section. Reviewed every row for a public observation, revision applicability, independent basis, falsifier and control. The plan validator accepts the eleven registered rows. The brief includes the fixture-reuse sentence verbatim. All local links resolved, all eleven pinned source links resolved in the mirror, and the class digests agreed with the receipt. The handoff material check found no flagged wording or raw listing. The changed-test selector selected zero tests for these records.

| Four-rule check | Count | Where |
|---|---:|---|
| Variation rows | 1 | X4.2 |
| Variations that are reversals | 1 | Reverse only cancellation and the holder’s release. |
| Orders left open | 1 | X4.4, cross-thread rejection of W1 versus grant of W2 in the overlapping expiry-wins history. |
| Observations needing more than a public call | 3 | X4.4 actual timeout at logical time, X4.6 exhaustive original schedules, X4.7 controlled overlap on original and mutant. |
| Remaining defect rows | 3 | X4.8 finished listener and handoff, X4.9 immediate grant and ownership, X4.10 identity of the propagated failure. |

The brief commit is jj change `xsnvmrnyyxvs`. Its repository-wide check reported seven ancestor trace-binding errors involving two older manifests. The default workspace holds both missing bindings. The documented recovery brings the manifests in with a merge by the integration owner. The check also reported five unpriced model calls and two previously used sources awaiting a decision (Google’s Ajax CDN and the Gradle snapshots distribution directory). The watcher’s decision record `12c4f7b2b0` says the Resilience4j generation may finish and return to the round.
