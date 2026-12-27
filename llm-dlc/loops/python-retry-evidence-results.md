# One Python method recovers while its sibling fails

This checks the [earlier observation](rust-retry-evidence-results.md#found-not-repaired)
and [the regression](../regressions/esc-590ebfaf4cff4d2eb908a9bb67d65daa.json)
using [invented methods](../../lib/tools/test_named_tests.py) and the
[real receipt writer](../../lib/tools/run_evidence.py). Only the test process
is simulated. No actual incident frequency is known.

## Before and after

A and B fail together. C passes on that first attempt. The runner retries
only A and B. The original reader at `acd0da2a3587` and the revised reader
give these answers for A and B.

| Retry | File | Before | After |
|---|---|---|---|
| A passes, B fails | Failed | incomplete, mismatch | retry-only, mismatch |
| A fails, B passes | Failed | mismatch, incomplete | mismatch, retry-only |
| Both pass | Verified retry | retry-only, retry-only | retry-only, retry-only |
| Both fail | Failed | mismatch, mismatch | mismatch, mismatch |

In all four rows C stays incomplete. The automatic comparison, explicit
guard lookup and record comparison agree. The named view displays
`passed on retry`, `failure` and `unknown` respectively for retry-only,
mismatch and incomplete. No row gains a match or changes the runner's exit.

## Conflicting evidence

The second control starts with a Python error and a failed assertion.
It failed on the original reader because recovery still read as incomplete.
The revised reader requires both attempts, their plans and counted outcomes,
matching target and profile, and an exit explained by a failing sibling.
The retry must cover exactly the initial failures. The file summary must
agree with the attempts. It cannot replace either one.

Missing, duplicate or damaged attempts, a different plan, profile, command
or sibling, a fixture error, an unstarted case and an unexplained exit all
leave recovery unproved. The guard result alone never supplies operational
confirmation. The two-run comparison and Rust reader are unchanged.

## Review controls

At `1034cd0592bd`, review exposed two other cases. The first reader
assumed the unittest command ended with the module. The proof and timing
profiles append `-k` and a method for each registration. Both profiles
therefore lost a legitimate recovery. Separately, an object in place of
the recovered-target list allowed a recovery on a malformed record.

The [tests](../../lib/tools/test_named_tests.py) use the actual tier command
builder and simulate the test processes. They now require the same filters
on both attempts, covering each failure. Missing or conflicting filters
leave the result unknown. Replacing only the recovered-target list with an
object also withholds credit. Neither profile was executed on real tests.
