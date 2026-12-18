# Does the first advantage last?

```sh
python3 loops/pelican-swarm-benchmark/crossing-study/persistence.py --story 530
```

Read the same 54 stories three ways. Count a YES when at least two
outside readers thought a child could retell how the ending was earned.
The readings were collected after debate and hidden from the workers.
Each version keeps its recorded trio wherever that submission is reused.

| Which version counts? | Both YES | Brief alone | File alone | Both NO |
|---|---:|---:|---:|---:|
| First proposal, even if vetoed | 40 | 1 | 6 | 7 |
| Advanced by the first vote | 41 | 1 | 2 | 10 |
| Sent to the blind ballot | 41 | 7 | 0 | 6 |

In six of those seven final disagreements the ballot chose File.
In the seventh it chose the original. Duplicate slots complicate this
count. Restricting to the 29 ballots with three different texts leaves
four disagreements. All four chose File.

Open [0530](crossing.csv#L3895-L3904). On Brief, the second rewrite brought
back the original text and the third got three YES readings. All three
readings on File's final submission were NO. The blind ballot picked
File and the [supervisor](crossing.csv#L4474) recommended it. The ballot
asked which story a family would read again. The panel asked a different
question. Even identical writing can get opposite majorities, as on the
[two File drafts of 0029](crossing.csv#L3107).

Inspect the polls too. Both peers said DONE after one round on 14 paths.
Seven finished with changed text after the required second debate and
any third debate. Two earned a third debate, 0172 Brief and 0431 File.
Of 58 paths where both peers still asked for more at the third round,
17 vetoed every rewrite. On [0447 File](crossing.csv#L792) the writer
recovered spread 12 three times. Each proposal lost.

I would preserve both the worker poll and separate reading questions.
Offer fresh readers the same anonymous finalist pairs in shuffled order.
Randomly assign the retelling or rereading question and repeat each
unchanged. That could distinguish different priorities from instability
on the same task. This comparison alone cannot rank the books.
