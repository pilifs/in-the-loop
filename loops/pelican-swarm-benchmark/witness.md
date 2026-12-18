# How did a four-to-four tie hide eight reversed votes?

In story **0390** the reader picked Brief on ballots **1, 2, 7, 8**.
The critic named **3, 4, 5, 6**. The mediator got the critic’s report,
the other worker’s objections and a checked total of four. The mediator
also named **3, 4, 5, 6**. All three totals match. None of the four
ballots named by the critic or mediator belong to the reader’s set.

Try the [small example](witness-study/quick.py) with Python 3.11 or
later. It needs only `quick.py`, `selection.json` and `witness.csv`
together. No account, model or network is needed.

```sh
study=loops/pelican-swarm-benchmark/witness-study
python3 "$study/quick.py"
python3 "$study/quick.py" 451
python3 "$study/quick.py" 172
```

On **0451** all eight opening reports gave the correct number of
votes for Brief. Each missed at least one ballot. On **0172** both
shared reports were exact. The mediator added two votes.

## Ask a reviewer

```sh
python3 "$study/decisions.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-witness"
```

Use a new directory and allow several GB for the last command. It
rebuilds the ledger from 21 public projections and verifies both
reviewers’ assessments. Open **witness.html** in the new folder.
Select **Open question** and choose [question.json](witness-study/question.json).
Follow each marked ballot to its source. Compare what went into
the critic’s request with what went into the mediator’s request.
Look for the original votes, the checked total and the other peer’s
reply. Choose **Pin turn**, select another turn and use **Ask a
reviewer** to save a comparison. Review your own words before sharing.

A question carries your text and the two views, including scope
filters, on this exact inventory. The example filter helps navigation.
It leaves the totals unchanged. Replay settings stay local. A second
reviewer can reopen the question with the same page or use Python.

```sh
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

To open a folder of saved questions, use the ledger and page from that
same rebuild. The inbox checks the file pins once, keeps up to eight
recent filter combinations in memory and writes one JSON result per
question in argument order. It stops at an invalid question.

```sh
python3 "$study/inbox.py" "$HOME/pelican-witness" "$study/question.json" > answers.jsonl
```

The `--binary` command uses an [installed itl](../../engine/cli/README.md)
to compare the ordered inputs, verify direct occurrences and trace
routes from each ballot through and around the checked total. A path
records dependencies. The private verifier also checked the initial
client bytes, including repeats. Delivery and influence remain unknown.
The shared history withholds manuscripts, responses and private hashes.

## What did the workers see?

[Ten rooms](rooms.md) each drafted 100 whole stories. This trial kept
all 54 crews from [Recount](recount.md). The other 946 stories are
outside its scope. Each crew started with two drafts, Brief and File,
and the same memo as before the first Recount debate. An earlier model
reader chose between those drafts for retelling and rereading, twice
per question in each order. No families participated.

The critic and defender each received both books, the memo, the eight
votes and reasons, and their manuscript names in vote order. **Early**
also included the computed Brief total. **Late** first showed that
number after the reports. Each timing had two copies per worker.
Scheduling order was shuffled. Each worker had to name the eight
choices in order. B means Brief, F means File. A malformed answer
leaves the report unresolved. The same text can occupy both slots.

A seeded assignment selected one timing per crew. Only its first
scheduled critic and defender reports went to the author. The author
challenged both. The peers replied independently, then a worker
mediator reconstructed the vote. From the author on, the exchange
contained the checked total. The original ballots and list of names
stayed out. All three workers voted on a starting manuscript.

Each round includes a challenge, a defense, a bargain, a rewrite
of all twelve spreads, opposing arguments, three votes and two polls.
The ledger keeps every round. Each request in the next round keeps
the opening exchange and the most recent round. A separate worker
chooses between the starting and last manuscripts. An unclear ballot
takes the first slot. Only after all worker ballots may supervisors
ask a worker to account for the submission. Heads question nominations
and an executive advises. None of these actions publishes a book.

## Change timing, vetoes and stopping rules

```sh
python3 "$study/review.py" --story 390 --timing early --keep single --cap 4
python3 "$study/review.py" --story 390 --poll both --keep unanimous --cap 5
```

In the viewer open **Replay rules**. The first change above stops at
the author. Both pairs of reports exist, but the author only answered
one. A different vote can require new reactions from both peers.
Stopping earlier needs another blind ballot. Follow `unsupported`
to the first requests without answers. The 108 settings are also
in `policies.json`. They cannot supply new replies or results.

| Setting | Values |
|---|---|
| `--timing` | Share the assigned reports with `chosen`, or always share `early` or `late`. |
| `--keep` | Require a `majority`, a `single` veto or a `unanimous` vote to keep the incumbent. |
| `--poll` | After four rounds, `staged` allows either peer to demand a fifth, then requires both. Try `either` or `both` for every optional round. |
| `--cap` | Limit each debate to four through seven rounds. |

## Could the unclear reports reverse the comparison?

The [plan](witness-study/plan.md) and [forecast](witness-study/forecast.md)
predate the trial. The second reader predicted more correct totals
with wrong ballots under Early on the 30 panels with disagreement on
at least one repeated vote. Compare the same story, worker role and
copy in each display. Among 116 complete pairs there were 21 such
reports with Early and 23 with Late. Four unresolved pairs leave
the difference between −3 and +1. This is a range of possible counts.
It assigns no probabilities. The forecast is open.

Recompute this on the full ledger with the installed Python reader.
Use the revision printed by `review.py` for `PIN`.

```sh
python3 engine/python/itl_inference.py "$HOME/pelican-witness/history.jsonl" \
  --pin "$PIN" --spool "$HOME/pelican-witness" \
  --pairs '{"kind":"witness-report","by":["story","peer","copy"],"arm":"timing","left":"late","right":"early","measure":"swap","where":{"step":"initial","split":true}}' \
  --bounds true
```

Change `split` to false to examine the remaining 24 panels. Change
`swap` to `exact` to ask whether all the labels match. The
[second reading](witness-study/reading.md) proposes a different test.
To compare two new assessments, copy [one](witness-study/investigator.json)
and [the other](witness-study/independent.json), change the question,
citations and judgment, then give `review.py` the two paths after
`--drafts` with a new `--out` folder. That computes new assessment
pins. The original observations stay intact.

## Check the evidence elsewhere

```sh
python3 "$study/check.py"
python3 "$study/scale.py" --history "$HOME/pelican-witness/history.jsonl" \
  --spool "$HOME/pelican-witness" --binary itl
```

The first checks the index, withholds a report, restores it, introduces
a duplicate and compares the running answer with fresh queries. The
second compares earlier same-story posts with Witness requests. It
tests which routes remain when some handoffs are held fixed. These
questions omit dispatch control links. The [Java comparison](witness-study/challenge.py)
applies the same [paired bounds](../../engine/python/inference.md#could-missing-observations-reverse-the-comparison)
to actual Commons Pool records, including missing lookups.

For an ordinary local journal, run `bash "$study/trace.sh"` in this
checkout with `itl` on PATH. It makes a private working folder, records
two public selections for 0390, then runs the same counter on each.
`itl inference` shows matching output bytes and different file producers.
The script adds the ballot comparison with the installed adapter.
It records a local calculation on the public evidence. The original
provider sessions remain private.
