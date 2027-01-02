# Campaign rehearsal

A campaign lets two to five pairs work on one objective. Their contributions meet on a private branch and reach the line once, as one
reviewed return. This folder holds what is needed to rehearse that. Campaigns exist only in isolated tests, and nothing here can start one, send a message or move a line
outside its own temporary folder. What has run and what came out is on the [results page](../../llm-dlc/loops/campaign-rehearsal-lab-q113-results.md), and how somebody would run a campaign in the [operator guide](operator-guide.md).

```sh
python3 -m factory.campaign_rehearsal              # the scenarios, and which have run
python3 -m factory.campaign_rehearsal parts        # which of the seven parts this checkout has, and as of which revision
python3 -m factory.campaign_rehearsal show closure # who takes part, what happens, what has to be seen
python3 -m factory.campaign_rehearsal judge closure RUN.json
```

| File | What it is |
| --- | --- |
| [objective.py](objective.py) | A program of a few lines, and contributions to it that really conflict, or merge cleanly and are wrong together |
| [scenarios.py](scenarios.py) | Eleven scenarios and the same objective under ordinary Pairs, each with its steps and what has to be seen |
| [facts.py](facts.py) | The words in which a run is told, what must never happen in any run, and what the comparison counts |
| [evidence.py](evidence.py) | The parts and their revisions, and whether the facts follow from the kept records |
| [examples.py](examples.py) | One invented good run of each scenario, to test the judge |
| [campaign_rehearsal_lab.py](../../build/orchestration/campaigns/campaign_rehearsal_lab.py) | A throwaway place in which the real parts work together, with one method for each step of a participant |
| [campaign_rehearsal_runs.py](../../build/orchestration/campaigns/campaign_rehearsal_runs.py) | Each scenario on these parts, from an empty journal to its result |
| [reader.py](reader.py) | From the records of these parts to the facts of a run |

## What the judge says

A run is a list of facts, for example that a message went out or that the branch moved. For each observation the judge answers
`shown`, `broken` or `no evidence`. Something that never happened is `no evidence`, never `shown`. Who takes part and what they
deliver comes from the scenario, not from the run. A refusal counts only if nothing else was wrong with what was refused.

A step that was refused is told as `tried`, with the facts that it `would` have made. The judge puts them into the run and has to find them forbidden.
Then it changes the one thing that the scenario is about, such as the pause or who asked, and has to find them in order. A `step` is a decision to move the
branch that is recorded and not carried out yet. A `freeze` names what goes to the review of the whole. Each return needs a new one after a pause, a
correction or another base, and an attempt from before it is worth nothing.

`scenarios.report` makes the result to keep, with the date, the revision of each part, all facts, the records, how the run ended and the gaps. It counts as a demonstration
only if the real parts Q107 to Q112 and Q146 ran together to the end, nothing stood in for them or was left out, and the facts can be read from the records once more. Git says whether each part
stood at its revision in the tree that ran. So copied facts with invented references show nothing.
Keep it as `NAME.json` in one folder. `results FOLDER` then says for each scenario what came out, or that it hasn't run. A result can be judged only by the version of the rehearsal that made it, and `results` names that version.

The invented runs show nothing about the Factory. Their merges, conflicts and checks are real Git and real Python. Who refuses what is written into the story.

## Run the scenarios

```sh
python3 lib/tools/experiment.py -- python3 -B -m factory.services.campaign_rehearsal_runs FOLDER closure   # only throwaway folders
python3 -m factory.campaign_rehearsal results FOLDER
```

[campaign_rehearsal_runs.py](../../build/orchestration/campaigns/campaign_rehearsal_runs.py) has one script for each scenario. It begins with an empty journal and ends with a file for `results`. Commit first: a run with
changed files of the rehearsal names them as a gap, and one with changed parts doesn't start. Most take less than half a minute. `three-pairs` and `five-pairs` take 50 seconds on a quiet machine and 90 on a busy one, and work over a minute belongs in the job queue.

`place` in campaign_rehearsal_lab.py holds one journal with a real private workspace for each seat, the queue, the messages with an invented key, the private integration and a writer with its own line.
`Camp` has one method for each step of a participant, `Pair` the same for an ordinary pair, and `Record` keeps what the parts wrote. Some things no part records, such as where a branch really stands in Git,
that a check ran again after a pause, or that a call was refused. The rehearsal adds these, and the reader knows them by who wrote them. It keeps a call as refused only if the part gave the expected reason and nothing changed.

**A step that a part can't do yet is left out and named.** `Record.cannot` makes the call, keeps the refusal and goes on. As soon as the part can do it, the run stops there, so that somebody writes the scenario to its end.
The queue hears of deliveries and of the work from [Q146](../campaign-receipts.md), which reads the records of the messages and of the pairs. If it heard of them from the fixture instead, the report would find that in the
records and name it as a stand-in, whether the run says so or not. Such a run doesn't count as a demonstration.

`reader.read` turns the records into facts. It believes no summary that it can work out itself: it recomputes the result of each check from its parts and the digest of each assignment,
and it follows each review back to both reports of the pair. It stops at a record that it doesn't know and at two that can't both be true. Every record has to come from whoever may write it, name its own document and belong to the state of the campaign at that moment.
What the reader doesn't compare is listed as `OPEN` in the [test file](../test_campaign_rehearsal.py), and a test changes each field once to keep that list complete. An ordinary message is free text, so the reader
can't say what it asked for. No record names the work of an ordinary round either, so the rehearsal names each round after its work.

[records](records) has what the parts wrote in five of the runs and in three shorter sequences of single steps. The tests read them, and change one thing in them at a time.

A contribution can be reviewed during a pause only if the queue had it in review before. Otherwise the two reports of the pair are kept, and the review follows after the pause.

**A paused campaign merges nothing.** It assigns, releases, accepts, closes and gives back nothing either. Consolidation stops new assignments and messages too, so both
of each pair close their round before it. In `final-admission`, the private branch stays at its last
passing head while a trial against a newer line fails. A reader records the refused `head` with the trial revision in `after`, the new
`mainline` and the `affected` task. The failed check names that trial. Only the dispatcher can reopen the return. The `campaign` fact
that returns to `active` names the `repair` task, the `trial` and the settled `submission`. The disposition must be `refused` or explicitly
`never-sent`. A missing record or an unknown reply cannot establish either.

Only the affected pair gets a fresh round. Its base is the last passing private head. The judge requires evidence of the new assignment,
the reviewed correction, the combination with the changed line, a new freeze and a positive review of that exact combination and base.
This route is for isolated tests only. A real campaign requires a new decision from Filip.

Stop and report a gap if a step would need the real roster, a real key, a real approval or a real workspace.

These boundaries stay open even after a good rehearsal: real agents that read and answer, real waiting times, a crash of the computer,
several managers in different sessions, and the archive and publication after a landing.

## The comparison

`five-pairs` and `ordinary` have the same contributions and the same last check, and both end when every seat has closed its round.
`counts` in facts.py says what is counted. A time appears only if every wait has one. `compare` prints the counts of the invented runs, which
show the form and no result.

The question for the rehearsal is whether one check pays for the campaign: the check of the whole after each merge. Under ordinary Pairs it runs
only after a landing, so the line can be wrong until a repair lands. In a campaign the branch stays at the last good state. If the contributions
don't touch each other, ordinary Pairs has fewer steps and no manager, and is the better choice.
