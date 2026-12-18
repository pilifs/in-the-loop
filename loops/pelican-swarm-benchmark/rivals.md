# What did the two rivals leave out?

A crew needs to change one spread and protect another. Its two
workers can debate for hours and never see the one book that
does both. Start with the [plan](rivals-study/plan.md) and a
[second reviewer's prediction](rivals-study/forecast.md).

## Try the worker protocol locally

Run the small test from the repository root. It supplies two
invented disputes and local answers. It takes the same path
through the eight competing manuscripts, challenges, vetoes,
blind ballot, supervisory questions and executive advice.

```sh
cd loops/pelican-swarm-benchmark
python3 -m unittest test_rivals
```

The [schedule](rivals.py) branches from round four of [Pact](pact.md)
immediately after the counteroffer. Each peer writes twice under
each priority. A seeded assignment puts the critic's first book
under one priority and the defender's first book under the other
into the debate. They see each other's reasons. Six drafts stay
sealed. The critic and defender challenge each other, reply, answer
the author and vote. A worker mediator casts the third vote.
**KEEP** selects the critic's draft when at least two votes say
KEEP. Otherwise the defender's book advances.

Each later round starts with the chosen book, the opening
exchange and the most recent round where present. The critic
and defender can release demands before the author rewrites.
They argue for both alternatives and exchange a further
challenge and response before voting. KEEP now leaves the
incumbent in place. After four rounds either peer can demand
more. After five and six both have to agree to continue.
Seven ends the debate. A blind reader chooses the starting
or last book. An unreadable answer takes the first displayed
slot. Supervisors only enter after all blind ballots.

## Follow the evidence

[rivals_review.py](rivals_review.py) checks each private attempt
against its prepared input. Its public table releases the two
numbered requests, decisions, check results, aggregate lengths,
timings and within-story equality. Only the private path has
the words and reasons. An input record establishes preparation.
Provider delivery, hidden context and the source of a worker's
idea remain open.

The final ballot row labels the incumbent, eight competing
drafts in priority, peer and copy order, then each proposal.
Protect comes before Change, critic before defender. For exact
texts the first distinct string is 1, the tenth A and the
sixteenth G. A separate label at each position compares word
sequences after case folding and punctuation removal. A dash
means the spreads could not be aligned. One label at spread
three says nothing about spread four. A whole spread may
return after its book lost, even if it was also in an earlier
version or a sealed draft.

[Saved questions](rivals_question.py) can pair different
stories, individual turns and replay settings. Both views
carry the same evidence revision. [The shared reader](debate_question.py)
recomputes the selected crews and stops at the first new
request on each path. An example filter only changes navigation.
Replaying a vote can expose the next missing answer. It cannot
predict a worker's next move.
