# Does a request for more debate find the hardest cases?

**Honor requests. Save some review time for crews that stopped.**
On [0882](../quorum-study/quorum.csv#L1854), both workers on both
paths said DONE after the second rewrite. The outside readers gave
[all six final readings](../quorum-study/quorum.csv#L6214) a NO.
They were judging whether a child could retell how the rider's
decision earned the ending. The workers never saw those judgments.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/crossing-study/challenge.py"
python3 "$loop/crossing-study/challenge.py" --all
python3 "$loop/quorum-study/quick.py" 882
```

I checked the frozen Quorum votes before seeing any new replies. For
each path I compared the last binding ballot, the poll that followed
it and the hidden trios on both manuscripts in that ballot. “Split”
means the three binding votes differed. “Rival” counts a NO majority
on the advanced version and a YES majority on the rejected one, only
when the writing differed. All majorities here were clear.

| Last worker poll | Paths | Split | NO on advanced | Rival |
|---|---:|---:|---:|---:|
| Ended after one rewrite | 89 | 20 | 13 | 2 |
| Two rewrites, fewer than two MORE | 31 | 9 | 9 | 3 |
| Two rewrites, both MORE | 80 | 15 | 20 | 10 |

At equal depth, **20 of 80** qualifying paths and **9 of 31**
other paths had a NO majority. Four additional rival cases disappear
when requiring different texts. One trio can count on both paths when
they advance the same submission. Of the 46 crews without a qualifying
path, six got a NO majority on both paths. There were no Quorum votes
for the other 900 original drafts.

- **0947 Solo** shows why to inspect a stopped path. All three voters
  took the rewrite. Both peers were done. The rejected book got three
  YES readings and the rewrite one.
- **0447** shows why to retain both qualifying paths. Both trios voted
  unanimously to keep their incumbents, and both pairs asked for more.
  Only Solo met the rival test.

## Which old dispute did we actually continue?

Twenty-six crews qualified on both paths. The initial calculation
started a fresh random generator at the selection step. That skipped
the room assignments and incorrectly predicted eight rival cases.
Replaying those assignments first gives **seven**. The script checks
all 54 selected paths and all ballot orders against the recorded draw.
Reply won the draw on 0447 and 0901, leaving both Solo rivals outside.
The draw included the rival on 0699 and left it out on 0736.

Choosing one eligible path per crew could yield as few as four or
as many as ten rivals. Each crew contributes to the minimum if every
option qualifies, and to the maximum if any does. Try
`challenge.py --seed 72` to get six. This changes the selection from
old evidence. New replies for a different choice remain unknown.

## Prediction before continuing

In **0901** all binding votes on both paths said KEEP, even though both
peers on each path kept asking for another round. The same incumbent
got three NO readings. Both rejected Solo rewrites got three YES readings
each. I predict at least one of the two new paths will again keep that
incumbent by majority at the first vote on a full rewrite. Track identical
texts separately. A vote to keep identical text says little about a lost
opportunity.

### Check against the new replies

The recorded path was Reply. Its last rejected version got three NO
readings. The forecast about the vote held. Brief kept the incumbent
unanimously, but the author had just submitted the **identical text**.
File took a different version by two votes to one. The first Brief vote
therefore tells us little about a choice between competing texts.
The next two Brief proposals differed and both lost unanimously.
[Check the votes](crossing.csv#L1393) or run `quick.py 901`.

## Try the selection on Commons Pool

Use the same [requirements query](../../../engine/python/inference.md#which-groups-have-all-their-inputs)
on two readings of the same input. If a review queue took only pairs
that both left the claim open, it would take 12 of 36 planned lookups.
Ten other pairs answered and 14 are missing. Three of those ten
(`0-1-ask`, `2-0-ask`, `5-0-ask`) agreed on refutation using a
diagnostic outside the registered search. A third reading with the rule
and source matched the registered disposition of open. At `2-4-ask`
the unchanged pair already split on a real refutation.
[The receipts](../../java-formal-verification/pool-status.md) separate
an explicit unknown answer from no reply.

These are leads for review. The hidden readers can disagree on identical
text, and a Java reader can lack the registered result. Try offering a
fresh check to a random sample of stopped crews alongside the requests.
Hold the checks out of both groups until voting ends, then compare how
often a different text survives and how often new readers agree.
