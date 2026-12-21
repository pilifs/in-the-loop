# Who changed their vote?

**Start with 0131.** The critic and defender gave the same votes in
three settings. The mediator heard different arguments for them.
Compare the preliminary majorities, then see what survived the debate.

From the repository root with Python 3.11 or later, run

```sh
loop=loops/pelican-swarm-benchmark
study="$loop/caucus-study"
python3 "$study/quick.py"
python3 "$study/quick.py" 778
python3 "$study/barriers.py" --story 440
```

These commands need only [quick.py](caucus-study/quick.py),
[barriers.py](caucus-study/barriers.py), [selection.json](caucus-study/selection.json)
and [caucus.csv](caucus-study/caucus.csv). They verify the two data
pins and use line numbers to locate each reply. The earlier votes come
from [Charter](charter-study/charter.csv) and readings from Charter and
[Accord](accord-study/accord.csv). The small view trusts that extraction.
The full reader below regenerates it.

## Open a discussion

```sh
python3 "$study/review.py" --out "$HOME/pelican-caucus"
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/challenge.py"
```

Choose a fresh output directory. Open **caucus.html** locally.
Use **Open question** with [question.json](caucus-study/question.json).
**Swap views** compares two turns, each with its own filters.
Choose **Pin turn** on another contribution, follow a related turn
and use **Ask a reviewer** to save your question. The links keep IDs,
revision and settings. They omit search text. Check your own words
before sharing. The public page withholds the writing and explanations.

- On **0131** check both critics' inputs. Closed repeats the original
  Marks request. Open adds six reports at positions 131 through 136
  before the same memo. Select the two mediators. Neither received
  those reports directly. The peer votes matched and the retained
  reasons differed. The mediators disagreed. The binding votes later
  agreed unanimously.
- On **0440** every opening vote was KEEP. Select **Rewrite 1**.
  The two new proposals drew opposite majorities on both readings.
  Compare **0778** for the opposite pattern. Nobody voted on these
  rewrites. **0841** illustrates a different problem. Even when
  the binding votes disagreed all four submissions had identical prose.
- Choose **Binding vote reversed** and compare all crews with
  **No retries**. The filter covers the six binding votes in both
  paths. It does not exclude later retries. The independent
  [challenge](caucus-study/challenge.py) also withholds retry answers
  and checks whether a third voter saw any withheld replies.
- Select the timeout on **0778**. Inspect each attempt, including the
  correction and unreported tokens. Open a turn marked **Planned**.
  Its sources describe the schedule only. In the public history the
  planned prompt has mode `gap` and reference links. An attempted
  prompt is separately observable even if the answer is missing.

**Interpretations** opens both accounts and their evidence. Save two
assessment drafts and check both using

```sh
python3 "$study/review.py" --drafts first.json second.json
```

The comparison is by story. The examples list only navigates within
the page. The reader recomputes the population, exclusions and gaps
from the stated comparison filters. It can report a cited story outside
that population. A returned assessment has no dispatch authority.

## What the workers had

The [plan](caucus-study/plan.md) fixed the 100 continuing crews before the
trial. The ten earlier rooms had produced 100 manuscripts apiece.
Their other 900 stories remain searchable. Both continuations start
after the original Marks memo. The same critic and defender vote
separately. The mediator hears both and votes. The critic then
cross-examines the result, the defender replies and all three vote
again. Two explicit KEEP votes retain the incumbent. Otherwise the
proposal advances. Only the second vote binds. Workers negotiate
across scenes, rewrite the whole book and argue both sides. Two
trios independently receive the anonymous proposal and a fixed objection
in the same shuffled batch. Their decisions stay outside the debate.
The seats repeat. Independence of their answers is unknown.

The first six judgments on the two opening books entered just the Open
critic and defender requests with retained reasons. Their order was
incumbent trio then proposal trio. The task supplied no key to that order.
The treatment also changes length. A match against a report means
a shared three-word sequence absent from earlier ledger entries,
verdicts and the fixed memo. [Tokenization and source masks](charter.md#ask-another-question-in-python)
follow Charter. Numbers apply only within this study and story.
Coincidences and paraphrases limit this test. Equality of reasons compares
the retained field, up to 700 characters. Equality of writing compares
exact manuscripts. Equal writing can carry different explanations.

The snapshot ends during the first outside review. The four text IDs
on the Open edit row refer to incumbent, proposal, Closed rewrite and
Open rewrite in that order. All inputs and identities can be verified
privately. The public reader verifies the plan, table and field
consistency. It trusts the producer on text measurements. It labels the
first comparison step `reopen` and the rewrite proposals `first`.
The two draft decision filters always refer to the binding opening votes
on this interrupted recording. Two matching judgments establish a
majority even when the third slot is missing. A split with no third
judgment stays unresolved.

## Change the selection or the rule

With the matching release binary on PATH, add `--binary itl` to a
saved question to locate direct report uses on both views. The native
positions start at zero. Display positions and field labels start at one.

```sh
python3 "$study/review.py" --story 131 --keep both --rule either --cap 3
python3 "$study/check.py" --binary itl
python3 "$study/scale.py" --binary itl
```

The first command requires both peers to keep the incumbent. Either
peer could request more debate up to a limit of three rounds.
Only the first rule can affect the available history. On a changed
advance the next critic would need a new request. Otherwise the path
stops at the shared review. No ballot is inferred.

To ask a different question, use the [Python interface](../../engine/python/inference.md)
on a checked history. This example looks for an added report whose
verdict appeared in the memo request without its reason.

```sh
PYTHONPATH="$study" python3 - <<'PYTHON'
from review import load, view
h,data = load()
print(h.watch_patterns(**view.SWITCHES).strata("role"))
with h.native() as index:
    print(index.occurrences(["post/abaseone0-130"],
          ["prompt/amarksmemo0-130","prompt/aclosedscout0-130",
           "prompt/aopenscout0-130","prompt/aopenjudge0-130"]))
PYTHON
```

[Barrier analysis](caucus-study/barriers.py) separately counts which
recorded replies would satisfy a proposed prerequisite. Scope can
be the whole studio, a crew or a single path. Require either both
arguments alone or all eight responses including the six readings.
Use `--json` for the missing IDs under every setting. These counts say
nothing about timing, which replies would arrive if work were rescheduled,
or how anyone would vote.

## Verify an interrupted private recording

Follow [Charter](charter.md#private-reconstruction) through its
`chain` definition. With this recording under `$recording/caucus`
and the earlier Charter trial at `$trial/charter`, run

```bash
python3 "$loop/caucus_review.py" --root "$recording" --charter "$trial/charter" \
  --pin 6a408741cae59bd70510aa3a68cfb96d462406f6050fda788c46e10f142ae7ab \
  "${chain[@]}" --out "$work/checked-caucus"
```

Keep the resulting writing and attempt history private.
The pin covers the interruption snapshot. No completion lock was
created. The first blocking turn was `aopencasekeep1-777` after three
timeouts. Leave the trial closed. A fresh comparison would need evidence
that requests of this length can finish inside the client deadline at
the intended concurrency. See the [results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md).
