# Which manuscript reached the other writer?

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
