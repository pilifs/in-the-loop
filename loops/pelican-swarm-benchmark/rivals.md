# Which drafts reached the debate?

The defender in **0461** received the same instruction twice.
In the first book, none of the twelve spreads changed by the
word check. In the second, spreads 9, 10 and 11 changed.
That met both requests. The critic wanted spread 11 rewritten.
The defender wanted 8 preserved. **Only the first book reached
the other worker.**

In **0086**, neither shared book nor its repeat met both
requests. Switching which worker had priority to change
spread 12 put two qualifying books in reach. Neither entered
the debate.

## Check a story in seconds

From the repository root with Python 3.11 or later, run

```sh
study=loops/pelican-swarm-benchmark/rivals-study
python3 "$study/quick.py" 461
python3 "$study/quick.py" 86
python3 "$study/decisions.py"
python3 "$study/rounds.py"
```

The first command only needs [quick.py](rivals-study/quick.py),
[rivals.csv](rivals-study/rivals.csv) and [selection.json](rivals-study/selection.json).
An asterisk marks the two shared drafts. Read each round's
four symbols from left to right. They show the proposal,
the vote winner, the winner of the last round and the blind
submission. Compare each position to the book that entered
that round. An equals sign keeps the words, x changes them,
and a question mark leaves the comparison open.

The [rounds report](rivals-study/rounds.py) asks a different
question. It keeps the original two requests fixed, including
when a later debate names different positions. Follow the
seven stories where only the sealed drafts met both requests.
A crew could still reach its own solution later.

## Open a question

Rebuild the ledger from 24 public projections. Allow several
GB of memory for the full reconstruction. Use a new folder.

```sh
out="$HOME/pelican-rivals"
python3 "$study/review.py" --out "$out"
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
```

Open **rivals.html** in that folder. Choose **Open question**
and load [question.json](rivals-study/question.json). Follow
the two attempts to the first challenge. Pin a turn, move to
another one and choose **Ask a reviewer**. Check your own
words before sharing the saved file. Anyone with this edition
can open it offline. A separate [replay](rivals-study/replay.json)
asks what happens when one vote can veto a rewrite, both workers
must agree to continue and the limit is four rounds.

```sh
python3 "$study/review.py" --story 461 --keep single --poll both --cap 4
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

The second command needs a built ITL binary. It checks which
paths from the six original inputs to the selected requests
went through each rival and which bypassed it. These paths
exclude dispatch controls. An opportunity to see a manuscript
cannot tell us how a worker used it.

## Change the selection

```sh
python3 "$study/shortlist.py" "$out/drafts.jsonl" --add repeat
python3 "$study/shortlist.py" "$out/drafts.jsonl" --add swap
python3 "$study/shortlist.py" "$out/drafts.jsonl" --room 5 --json
python3 "$study/challenge.py" "$out/history.jsonl"
```

The [small reader](rivals-study/shortlist.py) needs only the
draft excerpt and the installed Python inference reader.
It uses the [same comparison](../../engine/python/inference.md#what-did-a-narrower-shortlist-leave-out)
for the two books in the debate and a wider selection. Repeats
add four to six crews with a match. Adding the first copies
with assignments reversed also adds four to six, with different
examples. Adding all six gives seven to nine more. This is a
comparison of recorded options. No worker saw that larger menu.

The last command tests the [second reading](rivals-study/reading.md)
and the interrupted Java lookup trial. Edit copies of
[investigator.json](rivals-study/investigator.json) and
[independent.json](rivals-study/independent.json) to compare
another question on the same ledger. Pass both filenames after
`review.py --drafts`. This leaves the original assessments intact.

With a built `itl` on PATH, `bash "$study/trace.sh"` records
two local selections from the same public source in a fresh
journal. It checks shared ancestry and installs the reader.
The equality of the historical client inputs comes from the
pinned draft comparison. The local journal covers the selections.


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

### A preview can look like a complete book

In story 0841 a defender's second Protect draft looked like
twelve spreads in the short event display. The answer contained
23. The checked comparison is unknown. Read the public
`changes` field or use the private verifier with the complete
answer. Counting separators in the event display can turn a
missing measurement into a false observation.

On newer private events `choice_view` describes the display
of `choice`. It is `complete` for a full string or rendered
number, `prefix` for a clipped value, `title` or `title-prefix`
for the title of a structured book, and `unavailable` on a
failed attempt. Older events including this study have no
such declaration. A display of exactly 800 characters could
have ended there or been clipped. Full verification reopens
the captured answer and checks the display against it.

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
