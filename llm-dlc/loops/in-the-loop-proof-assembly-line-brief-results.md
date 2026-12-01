# Proof assembly line

## Serial baseline

The starting revision was `3dc5400a0026`. Running the existing `brief_queue.cmd_next` against a private queue with three generation entries and its ordinary generated-brief placement produced the following start ticks. Only the phase work, commit and inbox were fixture operations. Generation took two ticks, setup three, and domain work five.

| Case | Generate | Setup | Proof | Report |
|---|---:|---:|---:|---:|
| A | 0 | 2 | 5 | 10 |
| B | 10 | 12 | 15 | 20 |
| C | 20 | 22 | 25 | 30 |

The three cases took 30 ticks of work and 30 ticks elapsed. One proof slot was idle for 15 ticks. These are logical ticks, with no assigned wall-clock duration.

Two reproducible collisions occurred before rollout. Two calls to ordinary job naming with the same second and title returned the same ID. Submitting row R01 of `jobs/fixtures/batch-49.json`, changing its step, then redelivering the original manifest moved its current job from `f52b983f` to `337890fb` and back to `f52b983f`. Each delivery ran in a temporary repository.

## Acceptance results

The single-host dispatcher delivered three fixture reports at ticks 10, 15 and 20. All three retained the serial claim identities and outcomes. The three-stage workload contained 30 ticks of service. With one slot per stage, proof capacity idle for lack of input fell from 15 ticks to five. A single submitted PR completed at tick 10. The same schedule ran through the watcher's phase controller with stand-in phase durations. [Start and finish events](../../verification/experiments/proof-assembly-line/ticks.json) · [Controller and interruption tests](../tools/test_proof_line.py)

The T replay checked every recorded operation's two revisions against the new ten-case input lock. T04, T05 and T06 were ready. T01, T02, T07, T08 and T10 were blocked. T03 and T09 had no first-pass resolution. T04 was the first proof selected. When three proofs were ready and speculation had paused, a late prerequisite took the next setup slot. An interrupted continuation recovered its already-started controller leg and spent one admission. Superseded generations retain their evidence. [All ten dispositions and original job IDs](../../verification/experiments/proof-assembly-line/t-first-pass.json)

Two concurrent workers added independent tests in separate jj workspaces and independently timed the same existing Python test. Across the workers, three actual attempts included one failure and its successful retry. Each observation was redelivered once. The two opposite jj merges produced the same inventory digest and retained exactly three timings. The permission fixture also tested an authorized tier exception, a renamed test and an unapproved candidate. The Rust and Python inventory readers passed. Every legacy cost row agreed at migration. All 175 historical run-alone estimates now retain their individual samples, recovered from digest-checked stored logs and original job results. [Measured attempts and both landing orders](../../verification/experiments/proof-assembly-line/cost-collision.json) · [Exception and integrity regression](../../lib/tools/test_cost_observations.py)

A runner fixture raced identical submissions and two different cases with the same title. It ran two jobs, interrupted publication after artifact creation, then interrupted collection before writing the index. Two receipts, two separate watcher notifications and the repaired index were recovered from those same executions. A separate fixture merged a frozen log acknowledgment with an advancing generation session, preserving the published log and the current log. A conflicting source producer was refused and another producer landed. [Runner and collector interruption](../../jobs/test_assembly_publication.py) · [Trace writer](../tools/test_workspaces.py) · [Independent landing](../tools/test_landing.py)

## The mixed workload

The pinned list comprises Eclipse Collections #1434, Commons Lang #1635 and Spring Boot #51173. The implementing session authored the case questions. The list also went through the public URL intake and generation handoff in an isolated jj repository. That exercise used live GitHub metadata and the frozen authored text. It timed the handoff and real local commits. Separate paid model sessions were represented by controller fixtures. Production compilation, original JVM controls and native proof jobs ran on the verification runner. [Input list](../../verification/experiments/proof-assembly-line/urls.md) · [Independent intake timings and revision pairs](../../verification/experiments/proof-assembly-line/handover.json)

- Eclipse Collections #1434. The original BooleanArrayList insertion claim produced a replayed counterexample on the parent and a bounded proof on the fix. The ordinary-index preservation claim earned a proof on each revision. [Project review](../../verification/projects/eclipse-collections/eclipse-collections/1434/8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6-88982ba82c3195039ace015ef8ba88ddc979cfe4/review.md)
- Commons Lang #1635. Decimal precision produced a replayed parent counterexample and a bounded proof on the landed revision. The short-decimal, integer and exception controls passed on both revisions, yielding two further proofs. [Project review](../../verification/projects/apache/commons-lang/1635/1dd7cb14c233140a8e76ba5441b6360a239a98dc-5904c573ffacaa5d8836ffc2b346f400c8901ed1/review.md)
- Spring Boot #51173. Both revisions were pinned. The previously recorded S19 smoke-test operation needs an external OAuth provider at startup. The review identifies the missing comparable offline fixture. This case contributed zero formal conclusions. [Project review](../../verification/projects/spring-projects/spring-boot/51173/a07c43466b7231a6bd8c84b638ce89fe6b78fcff-d265e67685580d0b417b5bb192af1069eb12c5cf/review.md)

The setup of the two qualified projects rechecked the content-addressed original JARs and compiled a public caller against each actual ordered classpath. The first local Eclipse pin lacked both revisions and the public pin recovered them. Three initial job submissions encountered a conflicted source before running any step. The original commit objects remain retained locally for their receipts. Resolving just the unpublished path left the final tree byte-identical, and a scoped-commit regression now protects edits made while another session commits. The first checker jobs lacked the pinned compiler on their isolated PATH. Both stops are retained beside the successful retries. [Scoped-commit regression](../tools/test_commit_only.py)

## Throughput and operating point

The following figures replay the same receipts at a budget of 12 CPUs, 48 GiB of reservations, an 8 GiB physical memory floor, two download slots, 24 GiB of spool space, and three model sessions. Rates use the full elapsed time for all three PR dispositions. Two reports contained qualified evidence and produced six established side claims and two replayed counterexamples. The replay includes the same measured per-PR collector delays and uses one report writer. Source pins, actual setup and proof service times, controls and report digests are identical across settings. The shared checker starts warm. Its once-only cold build took 235.176 seconds in the real run.

| Generation / setup / proof slots | Elapsed seconds | First qualified report | Qualified reports/hour | Formal side conclusions/hour |
|---|---:|---:|---:|---:|
| Fully serial | 215.94 | 93.48 s | 33.34 | 133.37 |
| 1 / 1 / 1 | 97.87 | 67.10 s | 73.57 | 294.26 |
| 2 / 1 / 1 | 97.87 | 67.10 s | 73.57 | 294.26 |
| 1 / 2 / 1 | 96.29 | 36.60 s | 74.77 | 299.09 |
| 1 / 1 / 2 | 102.49 | 42.82 s | 70.25 | 280.99 |

Use two setup slots, one generation slot and one domain slot for this workload. The additional setup slot let the short decimal proof finish while the collection case prepared. Another generation slot left throughput unchanged. A second proof slot occupied session capacity while the blocked case still needed to return its result. The best setting used at most 11 CPUs and 32 GiB of combined reservations. The ready buffer peaked at one. Original report pickup delays spanned 25 to 85 seconds for the last receipt of each case and were longer than the rendering work. Completed checker work and publication are therefore measured separately.

The real campaign took 3,276 seconds from initial admission to its final useful receipt, including implementation, queue waiting and repairs. The first useful receipt arrived after 3,252 seconds and the first verified qualified report after 3,331.5 seconds. The verified reports were available after 3,391.3 seconds, giving 2.12 qualified reports/hour and 8.49 formal side conclusions/hour on this run. Superseded declared steps consumed 1.43 seconds. Inventory or index conflicts caused zero proof reruns. The matched replay isolates scheduling on this three-PR workload. A long-running deployment with independently billed model workers would measure inference, spending and host contention directly. [Per-PR latency, stage waits, publication lag, resource peaks and all events](../../verification/experiments/proof-assembly-line/mixed-comparison.json) · [Byte-identical report republications](../../verification/experiments/proof-assembly-line/publication.json)

The operating collector received the jobs while the feature was being implemented. A separate replay of the new collector used the four actual staged public receipts, verified them against their recorded collection digests, checked all 134 output files and sealed them in both delivery orders. The manifest and notification digests were identical. [Original publication replay](../../verification/experiments/proof-assembly-line/original-publication.json)

The original staged files were retained byte for byte, including whitespace in a generated Eclipse Collections control record. The three reports reopened in fresh processes and all 53 local links in the results, quickstart and reviews resolved. A publication-only repair supplied the real setup-record link for the blocked Boot report using its original evidence.

The final affected selection passed 93 of 93 suites, including the Rust tier reader. All 56 existing tier exceptions remained on their original test identities. The batch and landing regressions exercise recovery of missing job specs and preservation of an empty merge commit when another session has uncommitted files.

## Reproducing the measurements

Run these from the repository root. The tick model, T dispositions and matched scheduling comparison read committed inputs. The cost collision uses two temporary jj workspaces. The original-publication check also needs the digest-matching ordinary staged receipts on the collecting machine. The public admission exercise can be repeated with `mixed.py --admission` while the public PRs resolve to the recorded pins.

```sh
python3 verification/experiments/proof-assembly-line/replay.py
python3 verification/experiments/proof-assembly-line/t_replay.py
python3 verification/experiments/proof-assembly-line/cost_collision.py
python3 verification/experiments/proof-assembly-line/mixed.py
python3 verification/experiments/proof-assembly-line/mixed.py --check-originals
```
