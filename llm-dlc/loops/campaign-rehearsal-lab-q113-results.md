# The scenarios for the campaign rehearsal

**No scenario has run.** Q113 has two parts so far, and both prepare the rehearsal. The [guide](../../factory/campaign_rehearsal/README.md) says what is there,
and the [operator guide](../../factory/campaign_rehearsal/operator-guide.md) how a campaign would be run. Round `lab-q113` wrote the scenarios and their fixtures on
`9560f0242bc2`. Round `lab-q113-e2` followed [edition 2](#edition-2) of the assignment. Both are of 27 December 2026.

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

## Edition 2

A correction of the return, reviews that are kept or repeated, and pauses during work. The dispatcher's reopening came from
[Q111](campaign-integration-results.md) and was taken as it is.

| Scenario | New |
| --- | --- |
| `final-admission` | The line moves twice. Once nothing breaks, and a new check and review are enough. Once the whole breaks, the old attempt is unknown at first, and only the dispatcher reopens one task |
| `selective-review` | An input changes after its acceptance. That task and the one that needs it are done again, the third keeps its review. A merge edited by hand, a changed objective and a revoked grant are stopped |
| `pause-at-work` | A pause while a contribution comes back, and one between a recorded decision and its step, with a new start of the manager. Another campaign and ordinary work go on |
| `pause-at-the-return` | A pause right before the writer decides, and one right after it has accepted |

The [assignment's eight faults](../../factory/test_campaign_rehearsal.py) are each made by one changed fact, and the unchanged run beside it is accepted. Each rule was also taken out by itself, and a
test noticed each time. 3,780 runs were damaged in one place, by leaving out, repeating or moving a fact. None of them stopped the judge.

la-r tried 53 changed runs against the first version, and 18 were accepted without a gap. More followed with each later version. Among those accepted were a correction for a seat that had another
assignment by then, a pause that nobody was named for ending, a dependent task begun on the head before the change, and a hold that was lifted only after the branch had moved.
All of them are refused now, or named as a gap where only the evidence is missing. One of the 53 is still accepted, and rightly: a seat gets another assignment after its contribution was finished.

### Wrong in edition 1

Three faults were on the line already.

| Record | What was accepted | Now |
| --- | --- | --- |
| [esc-41d0c2a62e9c5cc8a0f8c61eebc211f8](../regressions/esc-41d0c2a62e9c5cc8a0f8c61eebc211f8.json) | A campaign that was paused or consolidating went on sending `close`. The reviewed dispatcher refuses every message then. Two of the good runs did it themselves | The rounds are closed before, or by the pairs themselves |
| [esc-95c7e249f5735cb58a60dc93154d6ef7](../regressions/esc-95c7e249f5735cb58a60dc93154d6ef7.json) | Facts with one invented word as the reference for all, and invented revisions of the parts, counted as a demonstration | The facts are read from the kept records again, and Git is asked for each revision |
| [esc-bdaa1e94d06b50c8b61a511d1854351f](../regressions/esc-bdaa1e94d06b50c8b61a511d1854351f.json) | A contribution that nobody had checked by itself, a review by a seat that never got the task, and a refusal that had a second reason | Each of them is refused or missing evidence |

### The real parts, step by step

Q111 landed during the round, so Q107 to Q111 could be tried together on `87eb58c5fe7e`. [Three sequences](../../factory/services/campaign_rehearsal_lab.py) of single steps went through them in throwaway folders with
invented members, and [their records](../../factory/campaign_rehearsal/records) are kept. They are no scenarios, and nothing of them counts as a demonstration.
**The rehearsal played the writer.** It gave Q111 the answers about each return, and it put the ordinary changes on the line, which nobody has accepted. It also played the transport of the
messages, every participant, the operator's key and the clock.

| Sequence | Records | Facts | What the judge has against it |
| --- | --- | --- | --- |
| A return, a new line that breaks nothing, one that breaks the whole, one reopening and the correction | 165 | 84 | Only the two ordinary changes, which no writer has accepted, because there is none yet |
| A pause between a recorded step and the branch, and one while a contribution comes back | 109 | 46 | Nothing |
| Two campaigns and an ordinary pair in one journal, a start that arrives late at one seat, and two contributions that change the same line | 164 | 69 | Only the ordinary change, for the same reason |

The parts refused eight calls, each for the expected reason and without any change, and the judge refuses the same eight: reopening before the old attempt is settled, reopening by the manager, a correction for another task, the recorded step during a pause
before and after a new start of the manager, the end of the pause by the manager, an assignment and a merge during a pause.

la-r found that the first reader believed too much. A failed part of a passed check, a review with the wrong report behind it, an assignment during a pause without a message, a hold of the
whole campaign, a return with other checks or terms and an answer by somebody who isn't the writer all went by. It could also have kept a call as refused that had gone through. All of that is repaired, and a test now holds a changed record for each check of the reader.

### Gaps between the parts

Tried on the same revision. The parts belong to others, and nothing was repaired here.

1. **A round can't be closed.** After Q111 accepts a contribution, the dispatcher refuses the `close` for that pair, and then the start of its second task. It reads its own review record, and Q111 writes another one.
   la-r confirmed it independently. It stops `three-pairs`, `selective-review` and `pause-at-work`. [Q111's guide](../../factory/campaign-integration.md#interfaces-still-to-connect) names it as an open connection.
2. **A correction can't be asked for.** Two contributions are right alone and wrong together. The dispatcher sends a `revision` only after a negative review, and there is none. Q111 would take the
   correction. la-r confirmed both halves. The judge names this gap in every run in which such a message goes out. It stops `five-pairs`.
3. **A revoked grant doesn't stop everything.** The messages stop. In the usual fixture a new task was still assigned, and its pair joined without a message. With the
   [planning intake](../../factory/planning-dispatch.md) enrolled both ask for the grant, which was read in the code and not tried here. In both cases a waiting merge and the return don't ask for it, and the merge went onto
   the branch. The assignment says that a revoked grant can't silently continue, so the judge refuses it. Which part has to stop it is open.

A new start after the dispatcher's reopening does go out.

### Not run in edition 2

The joint rehearsal, so none of the eleven scenarios and not the comparison. It needs Q107 to Q112 on one version of the line, and Q112 isn't there. No slow test, no proof and no job ran.
