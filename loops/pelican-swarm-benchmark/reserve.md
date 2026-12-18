# Which manuscript reached the other writer?

On **0151** both writers opened another manuscript. Both kept
their originals. The same two books and reasons reached the same
workers in the same order. In one debate all three votes went to
the critic. In the other all three went to the defender.

Start with a comparison you can reproduce in a fraction of a
second. From the repository root, use Python 3.11 or later.

```sh
study=loops/pelican-swarm-benchmark/reserve-study
python3 "$study/quick.py" 151 --why plain swap
python3 "$study/quick.py" 86
python3 "$study/quick.py" 189
python3 "$study/quick.py" --summary
```

You need only [quick.py](reserve-study/quick.py), [the table](reserve-study/reserve.csv)
and [the index](reserve-study/selection.json). Plain uses the
original pair. The other two debates let each peer inspect one more
book privately. Repeat offers their second attempt. Swap offers the
opposite priority.

On 0151, compare the first two rows of the `--why` report. Both
workers replied differently to the same prepared requests. Their
reasons enter the next two requests. The later votes compare
different conversations. This shows where the divergence first
became visible. What made a worker answer differently stays open.

On 0086 the defender nominated a replacement in Swap. The new
book met both requests and won. On 0189 the defender also
replaced a book. This time the replacement removed the only
match from the pair. Check [the independent reading](reserve-study/reading.md)
for a third case where the winning writer stayed the same while
a different book won.

## Review together

Use a new folder for a full reconstruction. Allow several GB of
memory and disk. The public tables omit creative text. No provider
or account is needed.

```sh
out="$HOME/pelican-reserve"
python3 "$study/rebuild.py" "$out"
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
```

Open **reserve.html** in that folder. Choose **Open question**
and load [question.json](reserve-study/question.json) to compare
the two opening challenges. Choose **Where did the three debates
diverge?** to compare another step. Pin a turn, navigate to a
second one and choose **Ask a reviewer**. Read your question
before sharing the saved file. A reviewer can reopen the views
and challenge your selection. The story list filters examples.
Room, debate and manuscript filters change the group being counted.

[Replay](reserve-study/replay.json) asks how many recorded paths
survive a single-vote veto, two votes to continue and a four-round
limit. Choose a different debate to continue and check which
request first needs a fresh answer. The reader preserves the old one.

```sh
python3 "$study/decisions.py"
python3 "$study/rounds.py" --earliest 1
python3 "$study/shortlist.py" "$out/drafts.jsonl" --compare plain repeat
python3 "$study/shortlist.py" "$out/drafts.jsonl" --compare plain repeat --winners
python3 "$study/challenge.py" "$out/compact.json"
python3 "$study/transfer.py"
```

**Rounds** follows the original requests even after a new
bargain. It also finds the first early agreement to stop and
counts what workers actually did afterward. A shortened path
would need a new blind ballot. **Shortlist** compares options
actually nominated or advanced across crews with distinct
requests. It uses the [same selection operation](../../engine/python/inference.md#what-if-each-case-has-its-own-shortlist)
as the transfer to Java. A missing result for the same draft
takes the same value in both lists.

For editable assessments, copy [investigator.json](reserve-study/investigator.json)
and [independent.json](reserve-study/independent.json). Pass the
two paths to `review.py --drafts`. A different question or
interpretation gets a fresh assessment pin. The originals stay
available. Use the following with a built `itl` on PATH.

```sh
bash "$study/trace.sh"
python3 "$study/scale.py" --history "$out/history.jsonl" --spool "$out"
```

The first records two local selections from one source in a
fresh journal and checks the installed reader. The second checks
which earlier posts could reach a given request through a
nominated draft. It compares those paths with the paths remaining
after excluding dispatch controls. To trace one saved comparison
through the full graph, run `python3 "$study/review.py" --question "$study/question.json" --binary itl`.

[Plan](reserve-study/plan.md) · [Independent prediction](reserve-study/forecast.md)

## Try two writing crews locally

Run from the root with Python 3.11 or later.

```sh
cd loops/pelican-swarm-benchmark
python3 -m unittest test_reserve
```

The tests use a local responder. They give the critic and
defender their two completed [Rivals](rivals.md) manuscripts
and the five negotiation posts that went with the incumbent.
Both workers face the same question. Would a second attempt
or a different priority justify replacing their draft?

* Plain holds the pair fixed.
* Repeat offers each worker a second book under the same priority.
* Swap offers their first book under the opposite priority.

**OPEN** privately supplies the corresponding book. **TAKE**
moves it into the debate. SKIP or an unclear request leaves
the nomination in place. KEEP or an unclear choice also keeps
the original. The worker’s question and private answer can
control selection. The other worker receives the nominated
manuscript and its original explanation. Neither sees the
private exchange at the start of debate.

All three debates use fresh calls. The writers challenge one
another, reply, answer the author and vote. The challenges and
replies retain the Rivals MORE/DONE response prompt. Their
reasons travel forward. Their codes have no routing authority.
Two KEEP votes among the critic, defender and worker mediator
advance the critic’s book. Otherwise the defender’s book
advances. One blind reader assesses each winner twice with
only the earlier reader objection. Those answers stay outside
the handoff.

A draw made before any replies chooses which debate continues.
A new round starts with that opening and the most recent round.
The critic asks for a change. The defender names a spread to
protect. A worker mediator offers terms. The defender can
release the author from the condition and the critic can
yield. The author revises the whole book. The workers argue
both sides and exchange another challenge and answer before
voting. Two KEEP votes now retain the incumbent. Otherwise
the rewrite advances. Both workers can demand more. Either can
trigger a fifth round. Both must agree to a sixth or seventh.

Another ballot compares the starting and terminal books blind.
If the choice cannot be read the first displayed book advances.
All crews finish before supervisors question a worker, hear a
reply and issue a recommendation. Department heads vote and
cross-examine each other. Executive advice does not publish a book.

## Check a branch

[The verifier](reserve_review.py) takes the private completion
pin and every parent directory in the order named by
`reserve.PARENTS`. The original inputs are needed to check
the actual client bytes. The public table reports whether the
Rivals assignment matched or its credit limit changed. The
private check reconstructs each of the two Plain challenges
with the previous assignment and compares its digest with the
corresponding initial Rivals request. The old receipt remains
unchanged. Provider delivery and shared memory remain unobserved.

The ballot row labels the incumbent, eight earlier drafts and
new rewrites in the [Rivals order](rivals.md#follow-the-evidence).
The comparison column has nine groups separated by plus signs.
The first eight cover the eight opening turns in order. Each
group compares Plain, Repeat and Swap. The ninth compares two
blind readings per debate in that order. Within each group
four successive strings of labels compare the initial input,
successful input, entire choice and shared reason. Reasons are
limited to 700 characters. Each string numbers distinct values
from one in first occurrence order. Labels cannot be compared
across strings, groups or stories.

The [question reader](reserve_question.py) lets another reviewer
change the debate, voting threshold, continuation rule and round
cap. All three openings have votes. Only one advances to revision.
Changing the debate needs a new first challenge even when the
winning manuscripts were identical. A different voting outcome
may instead need two polls. Replay identifies those missing turns
and leaves the original recording intact.
