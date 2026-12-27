# Campaign rehearsal

A campaign lets two to five pairs work on one objective. Their contributions meet on a private branch and reach the line once, as one
reviewed return. This folder holds what is needed to rehearse that. **No scenario has run.** Campaigns don't exist in the Factory yet, and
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

1. **Take over the words.** The states and names come from the page of Q107, because its contract isn't reviewed yet.
   Compare `FACTS` and `WORDS` in facts.py with the reviewed contract. The scenarios use the same words.
2. **Write one reader for each part.** It turns the events and receipts of Q107 to Q112 into facts and puts the source into `ref`.
   A reader never fills in what it didn't find. `covers` in a check names only contributions whose own check was part of it.
3. **Use the existing throwaway places.** The scenarios need these three:

| Place | For | Not tried yet |
| --- | --- | --- |
| `dispatch_lab.rehearsal` in `factory/services` | Journal, seats, grants and messages with a trial key | Anything of a campaign, two campaigns at once |
| `Repository` in objective.py | The private branch, conflicts and checks | jj workspaces, which Q109 uses |
| `Outage(case, baseline_files=objective.BASE)` in `llm-dlc/tools/test_writer_workflows.py` | The writer and its receipts | This call, and the two others in one run with it. Its tests are slow ones |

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
