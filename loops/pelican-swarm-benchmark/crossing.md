# Should the author get the original dispute?

Open **0901**. The workers kept the first story through two revisions,
then asked to keep working. A mediator summarized the disagreement.
The same author rewrote the whole story three times. **Brief** and
**Echo** started from identical client inputs. **File** also got the
two disputed manuscripts, arguments for each side and the votes.

## Start with one vote

Run from the repository root with Python 3.11 or later.

```sh
loop=loops/pelican-swarm-benchmark
study="$loop/crossing-study"
python3 "$study/quick.py"
python3 "$study/quick.py" 901
python3 "$study/quick.py" 882
```

The quick reader needs just [quick.py](crossing-study/quick.py),
[crossing.csv](crossing-study/crossing.csv) and [selection.json](crossing-study/selection.json).
It checks those inputs and shows line numbers for each vote.
Numbers in **text** labels identify identical writing within one story.
The small selection file supplies the old polls, selected path and
ballot order. The full reader independently rebuilds them.

On **0901** all three Brief voters kept the incumbent. Two File voters
took the new proposal. The Brief proposal had exactly the incumbent’s
text. Echo started from the same input and produced different writing. Follow those two decisions into later rounds. Then look at **0882**.
Both pairs stopped. All six outside readings of the final submissions
were NO. The workers never saw those readings. Open the
[independent challenge](crossing-study/selection.md) to see how many
other cases fall outside the rule.

A [second investigator](crossing-study/persistence.md) followed
the same outside question from first proposal through the vote and
the eventual ballot. Run it on **0530**. All three outside readers
said YES to Brief on retelling and all three said NO to File. The ballot
asking which book a family would reread picked File.

```sh
python3 "$study/persistence.py" --story 530
```

## Ask a second reviewer

```sh
python3 "$study/review.py" --out "$HOME/pelican-crossing"
python3 "$study/review.py" --question "$study/question.json"
```

Open **crossing.html** in that new folder. Choose **Open question**
and select [question.json](crossing-study/question.json). To ask your
own question, use **Compare author inputs**, or **Pin turn** on a
worker vote and select a later rewrite. **Ask a reviewer** saves the
view, pin, filters and your words. Another reader can change the
selection or follow later uses of a draft without changing your view.
The filters across the top change the calculation. Searching and
browsing examples change only what you inspect.

**Read reviews** opens both interpretations. To bring back a different
one, use **Return an assessment** in the question dialog. Keep private
material out of your own text before sharing. Verify the returned
citations and both calculations at the recorded revision.

```sh
python3 "$study/review.py" --drafts "$study/investigator.json" "$HOME/return.json"
```

## Rewind the workers' decisions

```sh
python3 "$study/review.py" --story 901 --keep both --rule either --cap 2
python3 "$study/traces.py" --story 901 --minimum 3
python3 "$study/challenge.py" --seed 72
```

* Change three conditions in the [decision replay](crossing_question.py).
  Require both peers to veto a proposal, allow either to ask for another
  round and stop at two. The cap binds even when both peers ask for more.
  Raise it to three to see the changed poll rule take effect. The
  recorded policy uses a majority of three to keep a manuscript,
  requires a second round and allows a third only on two MORE votes.
  The replay stops at the first new input on each path. Identical writing
  can still have a different reason. A changed history may require a
  fresh decision even where the same text would reach the ballot.
* Try smaller fragments. The primary check looks for words from a
  whole spread of the rejected version at the same position in a
  revision, differing from the advanced text. The exploratory check
  counts distinct three-word sequences from the rejected book absent
  from the seven common contributions, including reasons. They can
  appear anywhere within a spread. The threshold applies to the count
  of distinct sequences. Neither check tests whether the idea survived.
* Change which path continues when both qualify. This [alternative
  selection](crossing-study/challenge.py) uses Quorum evidence and checks the original draw against the recorded selection.
  The missing continuations stay unknown. The same script tries a
  two-reader rule on Commons Pool. It keeps missing replies separate
  from explicit votes to leave a claim open.

## Trace a surprising result

```sh
python3 "$study/check.py" --binary itl
python3 "$study/scale.py" --binary itl
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

Only the native comparisons require the built executable. The last
command locates the rejected submission in the two pinned input lists.
It also gives [shortest paths](../../engine/python/inference.md#how-did-the-source-get-there)
through the mediator's note and around it. Compare three readings
of the same history.

| Field | Which dependencies count? |
|---|---|
| `all_routes` | Include votes and polls that controlled dispatch. |
| `without_dispatch` | Set those control edges aside. A vote separately supplied as text still counts. |
| `incumbent_held` | Also stop at the advanced manuscript. Could the rejected text still arrive around the memo? |

A scheduling dependency alone cannot put a sentence into the request.
An old incumbent can be an input to the new manuscript that beat it.
Following either path could make a short handoff look much richer than
its actual text. Follow **Prepared inputs in order** for what the client
assembled. A new model request would be necessary to find out what a
worker would do with different evidence.

For a large survey, reuse the verified export. This command checks its
digest against the study revision, keeps the rows in a [private temporary
file](../../engine/python/inference.md#inspect-a-large-inventory-with-less-memory)
and loads the dependency index once.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
python3 "$study/scale.py" --binary itl --history "$HOME/pelican-crossing/history.jsonl" \
  --spool "$HOME/.cache/in-the-loop"
```

The survey checks every earlier post against each new request labeled
with the same story. It counts paths through and around that story's
memo, excluding dispatch controls. It keeps unobserved posts, checks
the results against the full ancestry of each target and prints one
example per combination. A planned post with no observed inputs
can still be a search candidate. No path means the specified links
do not connect these records at this revision.

Ask another question without changing the engine. For example, group
the first comparison by how many paths had asked for another round.

```sh
PYTHONPATH="$study" python3 - <<'PY'
from review import load, view
h, data = load()
for r in h.watch_patterns(**view.QUESTION).strata("eligible")["strata"]:
    print(r["value"], r.get("values", "unknown"), r["cases"], r["example"])
print(h["crossing/first/file/story-0901"])
PY
```

## What is on record?

The ten original rooms each wrote 100 complete drafts. This [schedule](crossing.py)
starts at the final worker poll in [Quorum](quorum.md). Both peers
asked for more debate on 80 paths across 54 stories. A seeded draw
breaks 26 ties. The inventory keeps all 1,000 stories. The mediator
gets the selected path's ledger through the poll. The three new author
requests follow a shared challenge, defense and bargain. Only File
prepends seven entries from the prior dispute. No arm receives Echo
or a senior decision. Later workers can see their own writer's rewrite
and reason.

After debate three blind readers assess every new proposal and each
original. Each sees the same objection and just one story, without
the author's explanation. The blind ballot compares the original
and the two final submissions in shuffled order. Duplicate texts
keep separate slots. An unclear ballot takes the first slot. A
supervisor questions a worker, hears the reply and rules. A departmental
challenge follows before executive advice. All outside readings stay
out of these decisions. No children judged the stories.

The [table](crossing-study/crossing.csv) extends the
[Quorum projection](quorum.md#inspect-the-inputs). On each ballot,
text numbers, spread labels and phrase counts all cover the advanced
and rejected manuscripts, Echo, then Brief and File rewrites in round
order within each path. A dash in the spread sequence leaves a book
unaligned. Checks use case-folded word sequences and ignore punctuation.
The schedule order makes reconstruction repeatable. Use the attempt
offsets and durations for elapsed time. The public reader checks
consistency and source pins. Only the private reader can recompute
equality and counts from the writing or verify prepared request bytes.

## Private reconstruction

Start with the [Quorum directories and parent arguments](quorum.md#private-reconstruction).
Use `next` for the new recording's parent folder and `work` for private
scratch. This command also writes a private page with the manuscripts
and reasons. Keep that page and the attempt inventory private.

```bash
chain=(--quorum "$new/quorum" "${parents[@]}")
python3 "$loop/crossing_review.py" --root "$next" --pin e3fd1fad229ff87c738bde4c511f89f59bd738a3386df9b5b54d1c6e69902e26 "${chain[@]}" --out "$work/checked-crossing"
```

Only this last command starts a fresh live comparison. It requires the
authorized accounts, private kit, parent chain and a new output folder.
Check any other recording with its own lock file's SHA-256.

```bash
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720 python3 "$loop/crossing.py" --root "$work/new-crossing" --kit "$kit" --workers 108 --pin fec8d7e2193714ad166b97fdc332eab5029adc77ee74ad21c415180837b63776 "${chain[@]}"
```

See the [trial record](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
for observed results, limits and the next proposed experiment.
