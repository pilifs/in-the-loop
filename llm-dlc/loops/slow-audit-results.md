# Slower test audit repairs

The 1 January 2027 audit on `5a6bb5b17f3c` (run `7c5ee08f7f9a457b8ef0054bebc2392f`)
had fourteen persistent Python failures and one recovery. The following checks cover the repairs through
`3547336124fb`. Series run `df64cfe121f44a1080e8b45013be681d` from `7cecbfa4de59` passed all
432 selected targets on the first attempt, with 4,814 executions, 56 skips and 288 matching saved cases.
All 16 guards linked to these 14 records passed. Four older guards were left out for time.
The full slower suite remains unverified.

## Timing and startup

- A full save of a failure and a skip erased both seeded histories. The same input now retains
  both and prunes a removed method. A retry adds a sample only on success. A damaged entry beside
  a successful neighbour still stops selection.
- A small caller blocked before attachment with 8 KiB child pipes on JDKs 8 and 21.
  With the JVM writing class loads to a file both reported the original JAR, call site and expected return.
  The real invocation check on JDK 21 rejected an unexecuted call and ignored a conflicting load message
  printed by the application. Four other timed-out upgrade methods await the slower suite.

## Test fixtures

- A staging lookup on a mock yielded another mock. A runner with its own state now demonstrates that
  both job formats wait for the last successful domain landing and share one frozen source.
- Three exports failed before preparation because the stand-in lacked the workload service binding.
  The real binding now reaches the receipt, five conflict outputs and staged model reuse. Both reviews reopen.
- The obsolete script lookup expected an output index to be read. The existing fast input test checks
  exclusion. The collector check now includes unreadable nested payloads, verifies the exact receipt
  count and index bytes, and reports the nested index separately.
- A failed writer copy now also reports the missing ledger. The problem archive still holds the exact journal bytes.
- The move rehearsal expected a particular reader to need a hand edit after it stopped using a literal.
  A disposable tracked file needs the edit with a literal and loses it with an import. The real move also passed.
- The example shop found zero cases when it asked the original checkout. It now loads both saved cases
  from its own folder and still checks interrupted writes and duplicate inputs.
- The action inventory lost five engine references and two implementation references across moves.
  The declaration check failed on the old paths and passes for all seven current locations.

## Concurrent work

- Two couriers could both see a pending command, then the second saw an existing attempt and raised.
  The test now orders those reads around an actual reservation. The transport is called once,
  a timeout stays unknown and the other courier exits normally. An unexplained attempt on a still
  pending command continues to raise.
- Runs `b170e2a70a2942909938f6f2fd12f2a7` and `d876877814e34c069bbf631158fa6c23`
  recovered only on retry in the journal binding failure case. With differently dated files for
  attempt 002, the previous case made attempt 001 look interrupted by another turn.
  With separate attempt directories the latest-turn check and all three recovery cases passed.

## Historical comparisons

- The movement reader stopped on a linear admission. It now verifies the request and the writer's
  replay receipt before comparing the original divergent heads. All 569 records agreed, including
  11 linear admissions. A different request or missing proof fails the new control.
- Arithmetic random-method summaries lacked a per-claim answers map. The reader now distinguishes
  expected violation counts from discrepancies with the JVM. It refuses a disagreement or absent
  comparison. Of 970 experiment records, 965 agreed and five had existing explanations.
- All 63 findings merges were accounted for. Four of the five newly explained refusals had competing
  edits to a shared section. In the fifth, both parents reordered shared entries. The five exact
  decisions are pinned in [the comparison record](../../replays/findings/known.json).
- The job-start replay previously found no local attempts in a private workspace. Its new fixture
  refuses a private-only attempts folder and locates the runner's folder beside the shared jj store.
  The set of the last 100 starts was identical at both ends of the audit and included all eight IDs
  printed as examples. Comparing by decision ID with the independent ITL journal matched all 100,
  including order, sources, running jobs and job states. A fresh history replay reached the five-minute
  probe limit, so current end-to-end replay confirmation remains open.
