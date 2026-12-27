# Every outstanding revision in one view

Round spy-q166, 27 December 2026, on `324a56b4d3302406cb26d975d87f3f47a87d7867`. All pairs, commits, answers and times are invented. Nothing is switched on.

## What was missing

The usual overview of pairs shows what each worker does now. Once a worker went on, its earlier reviewed revision was no longer in it. So a watcher
had to look often and remember what was still open, and each look of a model cost something even if nothing had changed.

The [collector](../../factory/watcher-collector.md) reads the pairs' shared journal and the writer's record instead. It keeps one view of every
revision that was handed over and isn't on the line, with where it stands and why, and proposes small ordered groups. It never asks a model. In
this round it also acts on nothing and tells nobody.

## Checked

| What | How | Result |
| --- | --- | --- |
| a real shared journal and a real writer, both made for this and thrown away | `python3 -m factory.services.rehearse_collector` | 30 of 30 |
| random histories of pairs, landings, holds, lost views and outages, against expectations written separately | 2,500 histories with 13,108 looks | no difference |
| faults planted one at a time in memory | 81, among them a moved deadline, a freed hold and a trusted old receipt | all noticed by the quick tests |
| 1,000 rounds with 7,976 events and 1,000 replaced handoffs | one look | 1.3 s, 0.3 s for the next one, 1.1 s after a restart |

The rehearsal covers what the assignment names: a worker who goes on, two reviews in one round, a held parent with a child and an independent neighbor,
a request whose sender was killed before the answer, a replaced line and a lost view. It also restores the journal from an older copy. A look changed no file of the
repository or the journal, and a change of the journal woke the loop within half a second.

Late, repeated, lost and unordered notifications can't change a result, because a notification only says when to look. A look without the last view
finds the same open revisions in the same order. It can't tell that a group had already been due if one of its members has landed since. The rest of
that group is then due two minutes after its oldest revision was ready at the latest.

## Two minutes or three revisions

Each pair hands over two minutes before its review. Landing one revision is assumed to take 60 seconds, one after the other. That is no measurement.
Every fifth notification of the steady arrivals is lost.

| Arrivals | Groups | Proposed after, median and longest | On the line after | Told | Not repeated | Notifications |
| --- | --- | --- | --- | --- | --- | --- |
| one every 15 minutes | eight of 1 | 120 s, 120 s | 180 s, 180 s | 8 | 0 | 24 |
| seven within half a minute | 3, 3 and 1 | 6 s, 120 s | 236 s, 401 s | 3 | 18 | 21 |
| 24, one every 75 seconds | twelve of 2 | 82 s, 120 s | 172 s, 180 s | 12 | 42 | 62 |
| a chain of four | 3 and 1 | 31 s, 120 s | 161 s, 221 s | 2 | 5 | 12 |
| two, and approved work waits for the second | 2 | 26 s, 41 s | 116 s, 131 s | 1 | 1 | 7 |
| two, and an approved flush | 2 | 31 s, 46 s | 121 s, 136 s | 1 | 1 | 7 |

*Told* counts decisions that somebody would hear of, and *not repeated* the looks at which one was still open and nobody was told again. There was
no model call and no action in any of them. The other settings on the same arrivals:

| | Told in the six cases | Longest time to a proposal |
| --- | --- | --- |
| each at once | 8, 7, 24, 4, 2, 2 | 1 s, or 15 s if the notification was lost |
| two minutes or three | 8, 3, 12, 2, 1, 1 | 120 s |
| half an hour | 4, 1, 2, 1, 1, 1 | 1,800 s, or 46 s with an approval |

Two minutes or three saves about half of the interruptions when revisions arrive closely, and costs a single one two minutes. A half-hour window
saves more and delays every ordinary landing by up to half an hour.

## What stands in for the real thing

- `answers.json` for landing holds, review verdicts, editions, approvals and decisions to drop a revision. The verdicts have the form that the parallel round for
  them has settled on. None of the other three parallel rounds has run together with this one yet.
- the checks of the jj workspaces when an invented pair reports, and the writer's integrity check when it lands
- the landing time in the comparison

## Found on the way

- An item could wait for a revision that was itself replaced, so nobody could have said what it waited for.
- With 500 replaced handoffs in the history each look took six seconds, because Git and the writer were asked about all of them again.
- One missing Git object could have made the whole writer look unavailable.

The reviewer found these before the first handoff:

- The reader trusted the part of the journal it knew. After a restore that part can be another one, so it now checks its last event at each look.
- A missing or broken answer about holds freed what had been held. The last good answer now stays until a valid one replaces it.
- A second pair that handed over the same revision later on moved the deadline of a group that was already due.
- A running loop went on after its switch had been removed, and a repository without a shared journal gave an error instead of saying that the
  collector is off.
- Another edition of the work left a proposal unchanged, and a review verdict for another assignment counted.

## Open

- Readers for the invented answers, and who hears of a decision.
- The first look at a real journal would list every old round whose reviewed revision never landed, or landed before a part of the line was replaced. No
  real journal was read, so their number is unknown.
- A refused landing of a revision that no pair had handed over yet isn't remembered.
- The slower tests haven't run, apart from six that the check before the first commit started by itself.
