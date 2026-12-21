# Why did the same reader change its vote?

Run this from the repository root with Python 3.11 or later. No model,
account or extra package is needed.

```sh
study=loops/pelican-swarm-benchmark/duet-study
python3 "$study/quick.py"
python3 "$study/quick.py" 390
python3 "$study/quick.py" 256
```

On **0390** the model chose Brief as easier for a child to retell and
File as the book a family would more eagerly reread. It did so twice.
Then look at the two votes with File listed first. Both choices
reversed, twice. **Repeating a question can confirm a preference for
a position.** A single vote count would hide that. Each call was a
fresh start in a shuffled batch. Copy numbers identify planned slots,
independent of which finished first.

On **0256** every opening reading chose File. The workers unanimously
chose Brief to revise. A worker picking a promising starting point
could reasonably disagree with a reader. The votes alone cannot
settle that interpretation.

One post-debate judgment on **0461** needed a retry. Its successful
request included an extra instruction. The overview counts the
returned vote. The full reader also reports results with that pair
set aside, retaining comparisons that still have both inputs.

For a portable first look, keep [quick.py](duet-study/quick.py),
[duet.csv](duet-study/duet.csv) and [selection.json](duet-study/selection.json)
together. The script checks the two file digests and shows the lines it
used. The small index supplies the earlier pair and the later ballot
order. Rebuild those from the original public projections for a full
check.

## Follow a disagreement

```sh
python3 "$study/decisions.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-duet"
```

Open **duet.html** from the new folder. Select **Open question** and
load [question.json](duet-study/question.json). Click **Order**, then
**Repeat**. The letters track drafts. The # numbers track positions.
Choose **Identical writing** to see how often switching slots is
possible without changing the writing.

Pick a row to compare two requests. In the ledger select an author
lookup or rewrite. Expand the inputs to see which entries carried
both a choice and a reason. Use **Pin turn** and **Ask a reviewer**.
The saved question contains your wording and references. Send the
recipient the public page or the same study, too. The recipient can
open the file in that page or recompute both views.

```sh
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

The second command also compares input sequences and traces the
original eight votes to the selected requests through and around the
opening mediator. Try it on two **rewrite** turns. A vote can have
an indirect path even when the author declined to reopen it.

A complete rebuild uses several GB of memory. The page includes just
the participating crews, their two incoming manuscripts' metadata and
the new turns. The verified history includes all 19 stages, including
the 946 stories outside the final comparison. The ledger shows earlier
IDs for references beyond the page. Writing and reasons remain private.

## What would a different rule disturb?

Ten original rooms each produced 100 complete stories. These 54 crews
continued from [Crossing](crossing.md), whose worker debates had
produced the two submissions Brief and File. One neighboring worker
compared them eight times. The critic, defender and author argued over
the results. The critic and defender voted independently after that
exchange. The mediator saw both decisions and cast a third vote.

The crew revised the winning story at least three times. Each cycle
included the author's choice of evidence, a challenge, a defense, a
bargain, a whole manuscript, two opposing arguments, two replies with
votes, a mediator's vote and two polls. The ledger supplied the opening
exchange and the most recent cycle. An OPEN also supplied all eight
original readings to the author for that rewrite. Either peer asking
for more after round three earned one more cycle.

The same reader judged the starting and ending books, again eight
times. These votes stayed hidden. A separate ballot chose one of
those two entries. Only then did the supervisors question the workers.
Department heads challenged each other's choices. Leadership advised. Four of 40 supervisor nominations had an unclear
number. The scheduler used the first slot for those four.
No book was published and no child readers participated.

```sh
python3 "$study/review.py" --story 530 --access never --keep single --poll both
python3 "$study/review.py" --cap 3
```

The first command withholds direct retrieval, allows one KEEP vote to
block a change and requires both peers for an extra round. The second
caps debate at three cycles. The default requires two KEEP votes.
The poll rule only applies after three rounds. The replay stops each
crew at its first changed input or earlier cutoff. It never supplies
answers to those new requests. Both source identity and the actual
voting rules matter, even if two submissions have the same text.

## Check the selection or supply another interpretation

[The plan](duet-study/plan.md) and [forecast](duet-study/forecast.md)
precede the responses. Read the [independent assessment](duet-study/reading.md)
and [Java comparison](duet-study/selection.md). The [investigator](duet-study/investigator.json)
and [independent reviewer](duet-study/independent.json) each cite observed fields.
Make copies, change a filter or an assessment and use
`review.py --drafts first.json second.json`. Inspect `discussion.json`
with `--out` to see the changed membership and citations. A new draft
cannot alter the observations.

```sh
python3 "$study/check.py"
python3 "$study/scale.py" --history "$HOME/pelican-duet/history.jsonl" \
    --spool "$HOME/pelican-duet" --binary itl
```

The first script checks the quick answers, removes a reading, restores it
and adds a late duplicate on a separate projection. The second needs a
matching release build of `itl`. It checks every earlier same-story
contribution against each new single-story request, excluding dispatch
controls. It compares the native summary with separate ancestry searches
and prints examples. A recorded route establishes availability. Delivery
to the provider, attention and causal influence remain unknown.

## Compare your own attempts

If you have [installed itl](../../engine/cli/README.md), run
`itl inference` after two recorded attempts. It compares declared
context and file producers and identifies changes in outputs. To
trace one input through a handoff, use the three IDs it suggests
with `itl inference --bypass SOURCE HANDOFF TARGET`.

For many sources against the same pair of attempts, export the
journal and use the installed Python reader. Choose a new working
directory for the export. Supply the two attempts, the handoff and
the list of distinct earlier sources you want to test.

```sh
itl python --inference .
head=$(python3 itl_inference.py history.jsonl --local)
python3 - "$head" "$first" "$second" "$memo" "$source1" "$source2" <<'PY'
import sys
from itl_inference import Ledger
_,head,a,b,memo,*sources = sys.argv
with open("history.jsonl","rb") as stream:
    h = Ledger.read(stream,expected=head)
with h.native() as index:
    for row in index.handoffs(sources,[(memo,a),(memo,b)])["comparisons"]:
        print(row["target"],row["counts"],row["examples"])
PY
```

A source can reach a target through the memo, around it, both ways
or neither. Keep these files private. The [Python examples](../../engine/python/inference.md)
also show how to build your own comparison on an inventory with
different fields, including gaps and alternative explanations.
