# Campaign rehearsal

A campaign lets two to five pairs work on one objective. Their contributions meet on a private branch and reach the line once, as one
reviewed return. This folder holds what is needed to rehearse that. **No scenario has run.** Campaigns exist only in isolated tests, and
nothing here can start one, send a message or move a line.

```sh
python3 -m factory.campaign_rehearsal              # the scenarios, and which have run
python3 -m factory.campaign_rehearsal show closure # who takes part, what happens, what has to be seen
python3 -m factory.campaign_rehearsal judge closure RUN.json
```

| File | What it is |
| --- | --- |
| [objective.py](objective.py) | A program of a few lines, and contributions to it that really conflict, or merge cleanly and are wrong together |
| [scenarios.py](scenarios.py) | Eight scenarios and the same objective under ordinary Pairs, each with its steps and what has to be seen |
| [facts.py](facts.py) | The words in which a run is told, what must never happen in any run, and what the comparison counts |
| [examples.py](examples.py) | One invented good run of each scenario, to test the judge |

## What the judge says

A run is a list of facts, for example that a message went out or that the branch moved. For each observation the judge answers
`shown`, `broken` or `no evidence`. Something that never happened is `no evidence`, never `shown`. Who takes part and what they
deliver comes from the scenario, not from the run. A refusal counts only if nothing else was wrong with what was refused.

`scenarios.report` makes the result to keep, with the date, the revision of each part, all facts and the gaps. It counts as a demonstration
only if the real parts Q107 to Q112 ran together, nothing stood in for them and each fact names the event or receipt that it was read from.
Keep it as `NAME.json` in one folder. `results FOLDER` then says for each scenario what came out, or that it hasn't run.

The invented runs show nothing about the Factory. Their merges, conflicts and checks are real Git and real Python. Who refuses what is written into the story.

## Before the rehearsal

1. **Compare the words.** The life of a campaign is the one of the [reviewed contract](../campaigns.md), and tests run each invented campaign
   through its rules and compare every single step with what the judge refuses. The states of a task still come from the page of Q110. Compare them once that contract is reviewed.
2. **Write one reader for each part.** It turns the events and receipts of Q107 to Q112 into facts and puts the source into `ref`.
   A reader never fills in what it didn't find. `covers` in a check names only contributions whose own check was part of it.
3. **Use the existing throwaway places.** The scenarios need these four:

| Place | For | Not tried yet |
| --- | --- | --- |
| `campaign_fixture.rehearsal` in `factory/services` | Admission, seats, managers and the end of a campaign | These scenarios, and its [stand-ins](../campaigns.md#use-the-contract-in-cam-02-through-cam-07) replaced by the real parts |
| `dispatch_lab.rehearsal` in `factory/services` | Grants and messages with a trial key | Anything of a campaign, two campaigns at once |
| `Repository` in objective.py | The private branch, conflicts and checks | jj workspaces, which Q109 uses |
| `Outage(case, baseline_files=objective.BASE)` in `llm-dlc/tools/test_writer_workflows.py` | The writer and its receipts | This call, and the three others in one run with it. Its tests are slow ones |

**A paused campaign merges nothing.** Consolidation stops new assignments too. In `final-admission`, the private branch stays at its last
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
