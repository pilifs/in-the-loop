# Outstanding revisions in one view

The collector lists every revision that a pair has handed over and the line doesn't have. It says where each one stands,
which of them to look at next and in which order, and what needs a person. A revision stays in the list when its worker
goes on with other work, when a message is lost and when the collector is restarted.

It runs in **shadow mode** only and is switched off. It has only seen invented pairs. It writes one folder of its own,
asks no model, tells nobody and never tries a landing. Nothing that lands, checks a hold or pushes today reads it.

## Read a view

```text
Outstanding revisions · shadow · journal #11 · line 45c631318d03
1 missing-review, 2 ready
Look at these, in this order (waited): Ash/one 6d5798a0f1e5, Birch/one 91bff67db944
Not checked here: holds, verdicts. Nothing in this view permits a landing.
Everything: FOLDER/view.json
```

Use `--full` for each open revision and the last hundred outcomes that needed nobody, and `--json` or the file for all fields.

| Stands | Meaning | Who is needed |
| --- | --- | --- |
| `ready` | all reviewers of the round reported it, and nothing speaks against it | somebody once its group is due |
| `missing-review` | handed over, and a review is missing | nobody. If only an earlier review exists, a person can confirm it |
| `moved-on` | the worker resumed or closed | somebody, if it was reviewed, holds up others or the worker has closed |
| `review-only` | a reviewer named it, and no worker handed it over | somebody once the worker hands over something else or closes |
| `held` | a hold covers it or something it contains | only the user |
| `blocked` | the pair reports a block, the base is private or replaced, a request was refused, a verdict isn't clear, or it contains something that can't go | the owner of the reason |
| `in-flight` | somebody has asked the writer to land it | nobody, unless there is no answer after ten minutes |
| `uncertain` | the evidence disagrees or is missing, or whoever asked for the landing has ended | somebody. An ended request is told after a minute, because it often settles by itself |

These leave the list: `accepted`, `satisfied` (it was there already), `indirect` (another landing brought it), `included`
(there for long, nobody asks how), `superseded` (the round has handed over a newer part) and `dropped` (somebody has decided so).
A receipt closes nothing if the line no longer has the revision. An earlier review never counts as a current one.

## When a group is due

A group is due two minutes after its oldest revision became ready, or as soon as it has three. Later arrivals start the next group
and move no deadline. An approved flush, or approved work that waits for one of its revisions, makes it due at once. Neither
permits anything. These are [trial settings](../build/orchestration/pairs/rules/watcher_collector.py), so far compared only with invented arrivals.

Parents come before their children. A revision that can't go holds up only those that contain it. If several pairs hand over the same
revision, the first one that is ready stands for all of them, and a hold on any of them holds it. A due group keeps its name while
its members land one by one. With new evidence, such as another review or edition, a revision gets a new place.

A proposal has its `id`, the ordered `members` and what is still `open`, their `evidence`, the `boundary` of all sources, the
reason why it is `due`, the `blockers` and what is `unchecked`. Whoever acts on it checks everything afresh. `authorized` is always false.

## What it tells, and when

A decision stays in the view until the facts settle it, and is marked `new` once for each change. Successes, repeated reports and
unchanged states are only counted. A due group that nobody has acted on is told once more after ten minutes.

If the journal, the writer or an answer from another part fails, all open revisions and decisions stay, and nothing new is proposed.
After a minute the failed source itself is told. When it is back, nothing is told twice.

The last view only adds what the sources can't say: the names of due groups, who has been told, past outcomes and the last good answers
of other parts. It is kept twice. If both files are lost, torn or changed, the next look starts from the sources alone. It finds the same open
revisions and tells their decisions once more. What is left of a group whose other members have landed since is then due two minutes after its
oldest revision was ready, even if three had made it due earlier.

## Answers from other parts

So far these come from an invented file, `FOLDER/answers.json`. No live reader is connected. All parts are optional.

| Part | Form | Owner |
| --- | --- | --- |
| `holds` | `{"complete": true, "at": MS, "rows": [{"team", "round"} or {"revision"}]}`, at most a minute old | the user's landing holds |
| `verdicts` | rows of the review verdict, with `handoff`, `scope`, `revision`, `disposition`, `nextCheck` | the pair that records verdicts |
| `editions` | by worker assignment, the digest of the work's edition | the assignment |
| `hurry` | `{"reason": "flush"}` or `{"reason": "dependency", "revision"}`, each with `at`, `approved`, `evidence` | whoever may approve it |
| `dropped` | `{"revision", "evidence"}` | whoever decided it |

A part that disappears, is too old or has the wrong form frees nothing. The last good answer stays, and new holds in it still count.
A verdict counts only if every shared field in it agrees. `expectedLine` is the exception, because a review stays good when the line moves on.

## Try it

```sh
python3 -m factory.services.rehearse_collector            # a real journal and writer, made for this and thrown away
python3 -m factory.services.watcher_collector_fixture     # the comparison of settings
```

The first starts itself with a home, state, stores and caches of its own. The [results](../llm-dlc/loops/watcher-collector-results.md)
have both. For other parts, `watcher_collector_fixture.example()` returns the view above.

## Before any live use

Only the user decides about it, and a separate review comes first. The switch is a file that nothing here creates. `FOLDER/mode.json` holds
`{"mode": "shadow", "repository": ID}` with the ID of the shared journal, in a private folder outside every checkout. Without it
`python3 factory pairs collect FOLDER` ends with exit 3 and reads neither the journal nor the writer. Removing the file switches it off again, also a
loop that is running.

`--follow` keeps looking: after each change of the journal or the writer, at each deadline and at least every 15 seconds. It ends with exit 3 when its own
code has changed, so whatever starts it has to start it again. These points are open:

- readers for holds, verdicts, editions and approvals in place of the invented file
- who hears of a decision, and how
- old rounds whose reviewed revision never landed, or landed before a part of the line was replaced. The first look at a real journal would list all
  of them. How many there are is unknown
- a refused landing of a revision that no pair had handed over yet isn't remembered
