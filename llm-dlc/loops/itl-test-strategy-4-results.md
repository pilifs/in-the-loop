# Round 4 · What the tests establish

Start with the [operating guide](../regressions/README.md#choose-a-strategy).
On base `56c7d3c49315`, a link could identify a guard but could not separate one test's
replayable decisions from its interactions with a client, filesystem or solver. The report
already distinguished sightings from defects. It grouped invariants and reasons separately,
so it could not flag the combination.

| Revision | Change |
|---|---|
| `c5fcdb427918` | Join declarations with the source, inventory and saved cases |
| `25daa42b25c7` | Check production rule changes, paths and the proxy's exact target |
| `6752f7cac9bc` | Replay setup waits and backfill four historical defects |
| `3ae48b279dff` | Flag independent defects with a shared invariant and missed check |
| `a178f85aad31` | Preserve unknown counts on a missing observation |

`python3 factory test strategy --json` resolves 14 behaviors, 39 distinct inventory tests
and 12 saved cases. The unreviewed inventory grew from 6,554 at `5984d052974d` to 6,641
on merging the line at `918728a6740b`, including the landed test tools at `1c52668f49ba`.
The setup wait check moved to the unit class `KeeperDecisions` in `2ce247d9f4`. Its
declaration follows the new selector. These numbers
describe the declarations, without claiming that the tests ran. Source discovery now reads
test definitions without estimating their cost a second time. In one local comparison the
proof lookup went from 1.68 s to 0.54 s. These are individual observations.

All five timing tests retain the decisions from [timing A](itl-test-strategy-timing-a-results.md)
and [timing B](itl-test-strategy-timing-b-results.md). See [commit spans](../regressions/strategies/commit-span.json),
[cycle stops](../regressions/strategies/cycle-stop.json) for two cases,
[turn silence](../regressions/strategies/turn-silence.json) and [uploader waits](../regressions/strategies/upload-wait.json).
No scheduling tier changed.

## Setup waits

[VF-151](../../verification/findings.md#vf-151-a-setup-agent-on-codex-or-antigravity-leaves-no-mark-of-the-jobs-it-waits-for)
has one [record](../regressions/esc-32a9bcd5969d46519d8e8411ee6a08fb.json)
with two additional sightings. The queue as observed with the mutable marker is missing.
[The synthetic case](../../replays/setup-waits/made-up-own-batch.json) supplies both inputs to
the production rules. Only the marked job counts, including while its collection awaits admission.
After admission the count is zero twice despite a running neighbor. A new leg or generation
ignores that marker. An independent reconstruction that counted the whole queue gave two
instead of one initially and one instead of zero after admission. Restoring the rule passed.
Cold component loading took 38.6 ms and one six-look replay took 0.230 ms in a single process.

The old and extracted rules returned the same batch and count across 96 invented views covering
marker validity, job state, drain and pending collection. The live caller still reads the marker
only once and retains the unread-queue check. A direct replay of an unread queue initially raised
`TypeError`. [The second case](../../replays/setup-waits/made-up-unread.json) requires an unknown
count until a successful read shows zero. **No run-loop pause is needed.** The optional batch
argument preserves old callers. The command, stored marker and watcher protocol are unchanged.

## Repeated mistakes

`python3 factory test escapes --patterns` found 16 independent escapes and five additional
sightings at `5984d052974d`. Including the other work on `918728a6740b` gives 22 escapes
and six additional sightings. Thirty guards resolve and 14 have recorded demonstrations.
The only family meeting the two-defect threshold was
[VF-144](../../verification/findings.md#vf-144-a-hard-kill-in-the-middle-of-a-landing-could-block-every-later-one).
Both fixtures had missed a competing owner. [One defect](../regressions/esc-e21f4734a61844df8f54c234d8faa9bb.json)
inferred ownership of a live process's lock. [The other](../regressions/esc-2c21deb4aef149f49880f2d4f1688c79.json)
swept another attempt's paths. Deriving a single list of candidate refs from the interrupted
step could keep recovery from even opening a neighbor's unreadable lock. A new lock with
identical bytes on the same ref still needs writer exclusion. This review leaves recovery unchanged.

- [VF-150](../regressions/esc-9248288247824aef8feceefd20471776.json) retains its three additional
  sightings and the [round 1 improvement](itl-test-strategy-1-results.md).
  With only `setups/made-up-vf-150` visible, `aca4df77ca7b` disagreed on the unshallowed entry
  and `da185afa0a32` matched. Both comparison runs reported complete with history off.
- [VF-141](../regressions/esc-7b89a88a0c5c4265983281e64ad632ae.json) missed the archive effect.
  The test reads the actual temporary directory archive after a writer commit and a plain commit
  hook. A successful exit alone cannot establish that either stored the records. The older
  findings support the fix revisions. The introducing heads and original handoffs remain unknown.

## Proof and proxy

[The conformance fixture](../../lib/tools/test_claim_strategy.py) uses invented Rust declarations
and first attempts. The native default proxy and recorded JVM-backed checks both matched.
The JBMC and auto test was left out, so the [live claim](../regressions/strategies/checker-conformance.json)
remained unverified. Replacing the proxy with a same-name test in another target or with the
saved-call test failed validation. Replays can cover requests, scheduling and verdict handling.
An actual verdict requires qualified solver and JVM execution for the stated corpus and bounds.

## After handoff

The reviewer ran `factory.test_commands.Checks.test_only_the_exact_pin_failure_reproduces_vf_150`
on the submitted guide and code at `c8bae6996846`. The [test](../../factory/test_commands.py)
expected a refusal for VF-151 after this series had added its record. The first series run
(`1f4e314d86b34f1daa155b232ec928b5`) omitted the unchanged method under its quick cutoff.
The [escape](../regressions/esc-f8fcbe02fc3a4fa1a7e2269cbabb234b.json) reproduced in 0.416 s.
The corrected test passed in 0.452 s. It queries the same number in a temporary folder before
and after adding a record. New entries in the public directory cannot break that control.
Run `df3d06ad91dc4061b70482dc24bd850a` passed 1,661 quick tests and 209 saved cases.
The guard query for `5984d052974d` confirmed that the corrected method ran and matched.

## Checks and remaining work

Quick run `3747cb6e4cb446ae809b273926eaaf4a` passed 1,632 tests and all 209 saved cases.
Named stand-ins for client filtering, the two commit routes and archive growth passed in
7.57 s. The queue replacement check was skipped by the unit profile and then passed with
both Git lock tests in 11.87 s total under the tool profile. The checks used temporary data.
Deliberate reversals ran under a 60 s, 1 GiB limit with swap disabled. No slow suite, whole
default run, timing tier, live proof or live agent trial ran.

1. At the next natural setup, confirm the client preserves the marker and resumes after its own
   batch despite unrelated work. Keep the separate first shallow-mirror pin observation open.
2. Compare owed seals with durable receipts over time to detect archive drift. Local readback
   only covers the exercised commits.
3. Review the owned-ref proposal against both competing writers before narrowing cleanup.
   Retain the real Git transactions. Classify other tests as their behavior changes.
