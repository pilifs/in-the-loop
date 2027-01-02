# The campaign rehearsal

**Not ready for a real campaign yet, and two known points are left.** All eleven scenarios ran on 27 December 2026 with Q107 to Q112 and Q146, in throwaway folders with invented members. Nine of them count as a demonstration.
In one, no message can ask for a correction. In one, a return lands although its grant was revoked, and that needs a decision of Filip.
The [guide](../../build/orchestration/campaigns/campaign_rehearsal/README.md) says how the rehearsal works, and the [operator guide](../../build/orchestration/campaigns/campaign_rehearsal/operator-guide.md) how a campaign would be run.

## The joint rehearsal

It ran on `e64a7bfae095`. That is `9e4003777826` of the line with a new version of the rehearsal, and every part stood there as it was reviewed. LAB and la-r had each checked before that the seven
reviewed parts are on the line and that no hold was known.

| Scenario | Seen | Result | What is missing or wrong |
| --- | --- | --- | --- |
| `two-pairs` | 5 of 5 | Demonstrated | |
| `three-pairs` | 6 of 6 | Demonstrated | |
| `two-campaigns` | 5 of 5 | Demonstrated | |
| `interrupted-manager` | 7 of 7 | Demonstrated | |
| `final-admission` | 14 of 14 | Demonstrated | |
| `closure` | 5 of 5 | Demonstrated | |
| `abandonment` | 5 of 5 | Demonstrated | |
| `pause-at-work` | 8 of 8 | Demonstrated | |
| `pause-at-the-return` | 7 of 7 | Demonstrated | |
| `five-pairs` | 5 of 7 | Went to its end without two messages | Nobody can ask for the two corrections. The pairs began them without a message, and the whole landed once |
| `selective-review` | 5 of 6 | **Broken** | The grant is revoked right before the return, and the writer lands it |
| `ordinary` | 6 of 6 | For the comparison | |

**Demonstrated** means that the real parts ran together to the end of the scenario, that nothing stood in for them or was left out, and that every fact follows from their records. It says nothing about real sessions.

The parts refused 31 steps that the scenarios try on purpose. Each was refused for the expected reason, and nothing had changed afterwards. The judge refuses 30 of them too. It has no rule for the last one, an ordinary message that waits for a landing.
The queue took 144 steps from Q146. The rehearsal works out for each of them which records make it true, and all agree.

**la-r checked it independently.** Seven runs were repeated in la-r's own workspace on the same revision, with the same counts, observations and order of events: `two-pairs`, `two-campaigns`, `interrupted-manager`, `closure`, `abandonment`,
`pause-at-the-return` and `ordinary`. The other five were only judged again from the saved files. All twelve files give the same result once more: 2,664 records, 1,255 facts and 78 of 81 observations.
la-r also followed the 13 connections and the 144 steps, and the revoked grant up to the landing.

**After the run the reader became stricter.** It is described [below](#found-with-q146). The stricter reader finds the same facts in the same files, so nothing had to run again.

**Simulated:** in every run a message arrived because the rehearsal said so, and all participants, the operator's key and the clock were invented.
Nobody read or answered anything. No waiting of people was measured, so nothing here says how long a campaign takes.

The twelve files hold every record, the facts read from them and the judge's answers. They are kept with the handoff report, and `results FOLDER` judges them again. The list of their digests has the SHA-256
`932eb220a63f3463be8c5307a14dcde0791bb567c2099fb8a99e68aecf913240`.

### The two runs before

**The first one, without Q146,** ran on `593594ee16da` earlier the same day, with 73 of 81 observations. Q146 had landed twelve minutes before and took no part. The rehearsal itself told the queue about each delivery, so no scenario could count as a demonstration.
`three-pairs`, `pause-at-work` and `interrupted-manager` stopped, because no pair could get a second task and no message could close a round. The revoked grant and the missing correction were the same as now. la-r repeated eight of its runs.
Its list of digests has the SHA-256 `b1b3e3b6644fac20d4cec0aebac978d3eb6ad54ec8f15791758d3a1e9434f568`.

**The second one,** with Q146 on `0ec0334e6485`, showed two mistakes of the rehearsal and none of the parts. The script of `selective-review` didn't close its last two rounds, so the campaign couldn't finish. The reader didn't repeat what a task needs when its work begins, so
`three-pairs` lacked one observation. Both are repaired, and its results don't count.

## What a campaign saves, and what it costs

The same five contributions, once as a campaign and once under ordinary Pairs. Two of them change the same line, and two are right alone and wrong together.

| | Campaign | Ordinary Pairs |
| --- | --- | --- |
| Signatures of the invented operator, who stands for Filip | 1 grant | 13, one for each message |
| Landings by the watcher | 1 | 6 |
| States of the line on which the check of the whole failed | 0 | 2 |
| Messages to a seat | 20: 10 to start and 10 to close. The 4 for the corrections couldn't be sent | 26 |
| Records of a manager's decisions | 6: five assignments and the end of the work. Beside them 7 trials, 5 merges on the private branch and 10 messages to a pair | 0 |
| Records of the dispatcher's steps | 10: admit, start the campaign, start its private integration, connect the queue, close, and give back five pairs | 0 |
| Reviews | 7 of contributions and 1 of the whole | 7 of contributions |
| Contributions handed over again | 2 | 2 |
| Checks of the whole after the first | 6 | 5, and only because the rehearsal ran them. Ordinary Pairs has none |

The two rows with records count what the parts wrote down, not how often somebody has to act. The number 9 for the dispatcher, which `facts.counts` gives, is another measure: it counts the facts of the judge, takes the admission twice, as campaign and as seats, and
has neither the start of the integration nor the connection.

- **What disappears:** a signature for each message, five landings, and the states in which the line is wrong.
- **What moves to the manager:** assigning, merging, trying the whole and asking for the return.
- **What stays:** one independent review for each contribution, and both corrections.
- **What is new:** a review of the whole, the dispatcher's steps, and a manager who has to be there.

**The 13 signatures don't show that Filip is asked twelve times less.** One message can go to several pairs, and under a standing or blanket approval `main:18` sends without asking each time. The landings and the wrong states of the line are real counts of these two runs.
If contributions don't touch each other, there is nothing to correct, and ordinary Pairs has fewer steps.

Repairs in the usual scope needed no decision of Filip: both corrections in `five-pairs`, a line that moved without breaking anything, and the reopened task in `final-admission`, which the dispatcher decides.

## Can the Factory run campaigns now?

**Not yet.** In these folders the parts keep their promises almost everywhere: private work can't land by itself, a pause holds back assignments, merges, the return and the end, a lost reply never lands a return twice, a wrong combination stays off the branch and the line,
and a pair gets its next task only after both have closed the last round. Three things stand in the way:

1. **A revoked grant doesn't stop the return.** Filip has to decide which part stops it. LAB recommends that a revocation pauses the campaign in the same step. The builders of the writer's guard recommend a check at the writer's
   last decision. Both can be done.
2. **No message can ask for a correction** of a contribution that is right alone and doesn't fit the others. Nobody has this yet.
3. **Real sessions, keys and waiting times** were never part of it, nor were a crash of the computer, the archive and the publication after a landing.

**What makes this result invalid:** another version of one of the seven parts, of ordinary Pairs or of the writer, a weaker judge, or a file whose digest isn't in the list. Then the scenarios run again.

## How it was prepared

Round `lab-q113` wrote the scenarios and their fixtures on `9560f0242bc2`. Round `lab-q113-e2` followed [edition 2](#edition-2) of the assignment and ran them. Both are of 27 December 2026.
The sections below say what was found on the way, in the order in which it happened.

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

Q111 landed during the round, so Q107 to Q111 could be tried together on `87eb58c5fe7e`. [Three sequences](../../build/orchestration/campaigns/campaign_rehearsal_lab.py) of single steps went through them in throwaway folders with
invented members, and [their records](../../build/orchestration/campaigns/campaign_rehearsal/records) are kept. They are no scenarios, and nothing of them counts as a demonstration.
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
   la-r confirmed it independently. It stops `three-pairs`, `pause-at-work` and the end of `interrupted-manager`. An earlier version of this page also named `selective-review`. That was wrong: after a changed input a pair does get its second round. [Q111's guide](../../factory/campaign-integration.md#interfaces-still-to-connect) names it as an open connection.
2. **A correction can't be asked for.** Two contributions are right alone and wrong together. The dispatcher sends a `revision` only after a negative review, and there is none. Q111 would take the
   correction. la-r confirmed both halves. The judge names this gap in every run in which such a message goes out. It stops `five-pairs`.
3. **A revoked grant doesn't stop everything.** The messages stop. In the usual fixture a new task was still assigned, and its pair joined without a message. With the
   [planning intake](../../factory/planning-dispatch.md) enrolled both ask for the grant, which was read in the code and not tried here. In both cases a waiting merge and the return don't ask for it, and the merge went onto
   the branch. The assignment says that a revoked grant can't silently continue, so the judge refuses it. Which part has to stop it is open. In the joint rehearsal the return landed with a revoked grant.

A new start after the dispatcher's reopening does go out.

### Found while the scenarios were written

la-r tried changed records against the saved runs. Two kinds went by at first, and both are repaired:

- **A copy of the first answer passed as a second question.** After a lost reply somebody asks for the same return again. The writer shows the same receipt, so the judge accepts that beside a refused second landing. Now it has to be a question of its own.
- **An answer of the writer wasn't tied to its attempt.** The refusal of an earlier attempt could stand for a later one. Now each request, refusal and landing has to name the attempt, the base, what it replaces and the landing record.

LAB's own check showed one wrong claim: that no ordinary round can wait for the line. It can, and in `three-pairs` it does. The dispatcher keeps its message back until `legend` has landed.

### Found with Q146

**The judge counted a round as closed when its seat had only read the message about it.** The record is [esc-4cb3d93c8dd94981856593c91e86c629](../regressions/esc-4cb3d93c8dd94981856593c91e86c629.json). It was so from edition 1 on, and the invented good runs had the same mistake.
Q146 counts only the seat's own close, and the first single step with it showed the difference. In a run where all five pairs read the message and nobody closes, `5baaf9638ed0` and `a74acbd6bab8` both say that every round is closed.
Now that run lacks the evidence. The first joint rehearsal isn't affected, because no message could ask for a close there and every pair closed by itself.

**A pair could begin its next task while a finished round of it was still open.** The record is [esc-b7b0da44a49a4190b1d6a64681db49f6](../regressions/esc-b7b0da44a49a4190b1d6a64681db49f6.json), and la-r found it. The judge asked for open rounds only when a seat was given back. The dispatcher of the campaign
had refused such a start all along, and two of the invented good runs did it. Now the judge refuses it too, and also a campaign that finishes with an open round.

**A step of the queue named records, and nobody asked whether they were the right ones.** la-r let the queue count a mere delivery as work, and the run still was a demonstration. This was in `0ec0334e6485` only, which never landed. The reader now works out
for each step which records of the assignment make it true and compares the list, its order, the version of the task and the digest.

**Then every field was tried.** la-r went on and found a message under another grant, a round closed under the name of another one and a reviewer joining as a worker, all of them in a changed copy of a real run that still counted. So each field of each record in a real run was changed once,
about 2,000 changes in `two-pairs`. The reader now checks for every record who wrote it, as of which state of the campaign, and whether it names its own document. Where two parts record the same thing, both have to say the same. What is still not compared stands in a list in the test file, by kind and with
the reason, for example the text of an ordinary message or the folder of a workspace. A test changes each field once more and fails for any other one. The reader also doesn't check a signature, because the key is invented, and doesn't compare the landing record of ordinary work as it does for a return. All records of the twelve runs pass the stricter reader with the same facts.

FAC found that the reader took every message of a campaign for one by its manager. The parent message comes from the advisor, and it can be read now. No run has sent one.

### Not run in edition 2

No slow test, no proof and no job. Each scenario took between 18 and 76 seconds on a busy machine and at most 46 seconds of computing.
