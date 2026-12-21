# Which votes got a second look?

Two workers asked to open vote 4. Their reader had voted for Brief.
They had missed something important on vote 3. The same reader got
the same input and picked File. Both workers had reported Brief there.

Try this with Python 3.11 or later. The small reader only needs
[quick.py](inquest-study/quick.py), [selection.json](inquest-study/selection.json)
and [inquest.csv](inquest-study/inquest.csv) together.

```sh
study=loops/pelican-swarm-benchmark/inquest-study
python3 "$study/quick.py" 86 --vote 4
python3 "$study/quick.py" 86
python3 "$study/quick.py" 256
```

The [two original votes](duet-study/duet.csv#L61) have matching
initial and successful client inputs, no retries, different choices
and different reasons. Look at the last four flags on both rows.
The client records cannot establish why the model changed its choice.

## Follow the debate

From the repository root, use the public tables to recreate the
review. Choose a new folder. The full reconstruction needs several GB
of RAM. The exported page runs locally without a server or account.

```sh
python3 "$study/review.py" --out "$HOME/pelican-inquest"
```

Open **inquest.html** in that folder. Start with **0086**.
Select vote **4**, then open the repeat in the story ledger.
Use **Open question** to load [question.json](inquest-study/question.json)
and compare both turns. Try **Pin turn** on a check and **Ask about
this** on a subsequent challenge. Review your words before sharing.
The file holds the question, revision, filters and turns. It leaves
out search text, replay settings and private writing. The person who
receives it needs the same page or the same public inventory.

- **0256** shows why giving a worker the original vote can still
  leave a question open. All eight votes picked File. Both workers
  asked for vote 8. Without its checked name each answered Brief
  once and abstained once. With the name all four answered File.
- **0390** shows the opposite problem. On vote 8 the critic got
  both Raw answers right and abstained on the first Named one.
- **0528** shows why valid requests matter. The defender chose no
  valid number but still answered Brief twice without a source.
  Neither format supplied a vote or name on this lookup.

The first two examples compare repeated model outputs. No children
participated. In all three cases you can inspect the later manuscript
decisions separately. A worker can identify a ballot correctly and
still make a case for the other draft.

## Which inputs reached the workers?

We kept the [Witness](witness.md) opening through the author’s first
reply. The 54 crews had two manuscripts, a mediator memo, two reports
on eight anonymous ballots each, a checked total and the author reply.
The workers shared that starting point. They left their subsequent Witness
decisions behind.

Each peer independently asked which of the eight votes to open.
Raw supplied their own request, the selected ballot and its reason.
The task explained which position corresponded to which manuscript.
Named appended a checked name for that one vote. Invalid requests
received neither the vote nor the name. The original votes came from
one model reader per story. That reader considered retelling and
rereading twice in each presentation order.

We shuffled both formats and two copies per peer. Only the first
scheduled answer from each peer in the assigned format reached the
debate. The crew saw both lookup requests and the two selected replies.
The original ballots and checked names stayed out of this exchange.
Every peer challenged the other and answered a challenge. The author
offered terms. The critic, defender and worker mediator then voted
on a starting manuscript.

Each round has a fresh question, defense, negotiation, rewrite of all
twelve spreads, two opposing arguments, three votes and two polls.
Two KEEP votes block a rewrite. A different draft can still contain
identical words. Earlier polls are advisory. After four rounds either
peer can demand a fifth. Both must ask for a sixth and again for a
seventh. Every turn stays in the ledger. The next round receives the
opening plus the latest round. After a blind choice between the
starting and final drafts, supervisors question a worker on each
submission and judge it. Heads challenge nominations. The executive
advises. This grants no publication authority.

## Try a different decision

```sh
python3 "$study/review.py" --story 86 --display named --keep single --cap 4
python3 "$study/review.py" --story 86 --keep unanimous --poll both
```

Use **Replay rules** to try the same changes interactively. The
108 combinations are available in `policies.json`.

| Option | Values | What changes |
|---|---|---|
| `--display` | chosen, raw, named | Which first answers the other peer receives |
| `--keep` | majority, single, unanimous | KEEP votes needed to block a rewrite, including the starting vote |
| `--poll` | staged, either, both | Votes required for optional rounds |
| `--cap` | 4 through 7 | Last permitted round |

A change in shared answers stops at both challenges. A different
rewrite decision needs both peer reactions. An earlier stop needs
a new blind ballot. Inspect `unsupported` for the missing requests.
Even matching text can have different origins.

## Disagree with the selection

```sh
python3 "$study/decisions.py"
python3 "$study/rounds.py"
python3 "$study/challenge.py"
python3 "$study/check.py"
python3 "$study/receive.py" "$HOME/pelican-inquest" "$study/question.json"
```

The [plan](inquest-study/plan.md) and independent
[forecast](inquest-study/forecast.md) precede this run. For the
[second reading](inquest-study/reading.md) the reviewer looked for
mistakes that both workers shared. Try **Both missed, neither asked**
and compare it with **Same vote requested**. The example filter narrows
the list. The totals use the room, manuscript identity and shared
format filters at the top.

Among 208 comparisons of the same story, worker, valid lookup and
copy, 102 Raw replies and 199 Named replies were correct. There were
81 Raw and nine Named abstentions. Allowing either outcome for each
abstention gives a gain of **16 to 106** correct replies. Four
invalid requests add eight comparisons without a ballot. Treating
these too as open widens the range to **8 to 114**. These are
possible counts in this inventory. The copies and workers share
material. No probability model or independence is assumed.

The checked name could simply be copied. Whether it helped more
with File first remains open. The possible difference in gains
per 100 pairs runs from −30.39 to +55.05. Compare against
[Commons Pool](../java-formal-verification/pool-status.md) with
the same [bounds per factor](../../engine/python/inference.md#which-factors-could-the-missing-replies-reverse).
There, missing replies could erase the observed change in replay
requests across menus or reverse the one across models.

Copy [one assessment](inquest-study/investigator.json) and
[the other](inquest-study/independent.json). Change the questions,
citations and proposed experiments. Pass both paths to
`review.py --drafts LEFT RIGHT --out NEW_FOLDER`. The reader computes
new pins while preserving the inventory. Use `receive.py` with many
question paths to check a batch on the same history. For native
paths add `--binary itl` to `review.py --question FILE`.

## Open the sources

With the release binary on PATH, run these from the checkout.

```sh
bash "$study/trace.sh"
python3 "$study/scale.py" --history "$HOME/pelican-inquest/history.jsonl" \
  --spool "$HOME/pelican-inquest" --binary itl
```

The first records two local commands selecting different lines from
one file made from the published votes. It compares their declared
inputs using `itl inference` and the installed reader. The retained
votes supply separate evidence about the original model requests.

The second checks the large history against its digest. It looks
for earlier contributions that reached a request through the
critic’s answer, around it, both ways or neither. Dispatch controls
are excluded. It compares each summary with separate searches.
A checked name is derived from a table containing **all eight**
votes. Hold that representation and the earlier accounts fixed to
see which individual ballots still have paths into the debate.
An ancestor alone cannot tell you what the worker read or used.

[Scheduler](inquest.py) · [Verifier](inquest_review.py) ·
[Question reader](inquest_question.py) ·
[Results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
