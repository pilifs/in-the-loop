# The scenarios for the campaign rehearsal

Round `lab-q113`, 27 December 2026, on `9560f0242bc2`. This is the first part of Q113, the scenarios and their fixtures.
[The guide](../../factory/campaign_rehearsal/README.md) says what is there and what has to happen before the rehearsal. **No scenario has run.**

## Checked

The small repositories are real Git and real Python. The runs that the judge reads are invented, so they show nothing about the Factory.
Each observation of a scenario and each general rule has at least one spoiled run that it has to notice. A rule without one fails the test.
While the judge was being built, la-r tried it with other spoiled runs and found several that were still accepted.
The judge took its expectations from the run, didn't tie a review to its owner, and a lost reply hid a missing review. All of that was repaired before the handoff.

## Found after the handoff

la-r found in `2ac213b02fae` that all 16 new tests were registered as if they stayed in the test process, although the class setup of
all of them starts Git and the checks also started Python. The record is [esc-9a0f71b9579745b9bf2e10b001edd77b](../regressions/esc-9a0f71b9579745b9bf2e10b001edd77b.json).

The estimate reads the calls in the test file and doesn't follow them into the module under test. That is intended and stays as it is.
The fixture now asks Git itself whether the new repository is one of its own. That is a useful check, and the estimate sees it.

| Test file | Tests on a repository | Tests without one |
| --- | --- | --- |
| At `2ac213b02fae` | 16, all registered as in process | none |
| Repaired | 15, all registered as tool tests | 3, in process |

With the question to Git taken out again, the first guard fails, because the estimate then finds no process in the 15 tests.

la-r's second look found that marking the tests wasn't enough. In a run that wants only tests in the process, all 15 were left out, and the class
setup still made 10 repositories. The marks now stand on the two classes, and such a run makes none. A second guard loads the file as that run
does and fails if the marks go back to the tests.

Four of the judge's tests had meanwhile dropped out of the quick runs. They counted as slower than 0.2 seconds, because each test carries a share of its class setup.
The setup took 1.3 seconds for the nine invented runs and takes 0.34 now. The checks of the small program run in the test process instead of a new Python for each,
a commit's files are read once, and Git no longer waits for the disk in these throwaway repositories. The nine runs are the same as before, fact by fact.

la-r found a mistake in this while it was being built. The remembered files were handed out as the same object, so somebody who prepared a repair changed the failed
commit in memory, and its check passed. Everybody gets a copy now, and a test covers both directions.

## With the reviewed contract

`9209f17c4e10` was reviewed and couldn't land. [fac-q107](campaign-membership-results.md) had landed minutes before and added its paragraph at the same place in the guide of
the factory. Both paragraphs stay. The [contract](../../factory/campaigns.md) was reviewed by then, so the scenarios use its words now.

- The state `integrated` was an invention of these scenarios and is gone. From landing to closure a campaign is `consolidating`.
- A manager is replaced only during a pause. Seats are given back only after the end.
- While a campaign consolidates, only a correction may still go out.

Tried with the rules of the contract: a consolidating campaign refuses new work, can't be started again, and a pause brings it back to `consolidating`.
So the contract doesn't say how a repair is given out when a new base breaks the whole at that point. That is open and wasn't decided here.

## Found in the revision with the contract

la-r tried the judge of `a82ce44dc289` with what the contract forbids. Seven wrong runs were still accepted, and with invented sources
each of them counted as a demonstration. Six of them stand in three records. The seventh was a campaign closed by its manager, which only the dispatcher may do. It is refused now too.

| Record | What was accepted | Now |
| --- | --- | --- |
| [esc-c0cea30be063489f90e6668acc41900d](../regressions/esc-c0cea30be063489f90e6668acc41900d.json) | A manager replaced by the same manager, or a new generation without another manager | Both come together, during a pause |
| [esc-19203d6993a34a7da9de423ba096248c](../regressions/esc-19203d6993a34a7da9de423ba096248c.json) | A return without a consolidation, a repair that nobody gave out, a correction for a task that was never assigned | Each of the three is refused or missing evidence |
| [esc-14ae3ffcad3b4eb39018615ab92d13fe](../regressions/esc-14ae3ffcad3b4eb39018615ab92d13fe.json) | The four seats of two pairs given back one by one | A pair is given back as a whole |

The good examples had been run through the rules of the contract. Nobody had asked whether the judge refuses what the rules refuse. A new test does that. It takes every step
from every phase, by the dispatcher and by the manager, and compares both answers. It found one more gap at once: a manager could end a pause.

`final-admission` still needs a correction while the campaign consolidates, and the contract has no way for it. The correction in that run is a stand-in. Every run
in which such a correction goes out names this gap and never counts as a demonstration, until a reviewed contract gives the answer.

Each repair was taken out by itself. Ten of ten were noticed by the tests that guard them.

## Not run

No slow test, no proof and no job. The stand-in writer `Outage` and the throwaway journal haven't been tried with these files.
