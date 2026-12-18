# Which promises survived the rewrite?

On **0461**, the critic asked for a change on spread 9. The
defender wanted to preserve spread 8. The author did both by
a word check. Both workers voted to take the proposal.
On a repeat with the same client inputs both voted to keep
the earlier version.

Give them a list of the spreads that changed. Now the critic takes
the proposal twice and the defender keeps the incumbent twice.
Each person’s votes got more consistent. They disagreed with
each other.

Try this with Python 3.11 or later from the repository root.
The small reader needs just [quick.py](pact-study/quick.py),
[selection.json](pact-study/selection.json) and
[pact.csv](pact-study/pact.csv) together.

```sh
study=loops/pelican-swarm-benchmark/pact-study
python3 "$study/quick.py" 461
python3 "$study/quick.py" 256
python3 "$study/decisions.py"
python3 "$study/rounds.py"
```

The asterisk marks the responses that reached the debate. Follow
one request across four observations. Read each symbol relative to
the manuscript the workers started that round with.

| Mark | At that position |
|---|---|
| `=` | Same sequence of word tokens, ignoring case |
| `x` | Different sequence |
| `?` | The request or the alignment was unavailable |

The four observations are the **proposal**, the **vote winner**,
the **last round’s winner** and the **submission**. A veto can
restore words immediately. An author can bring them back later.
A blind vote can send the starting book instead. The comparison
stays at the numbered position when a scene moves. It cannot say
whether the idea survived.

## Ask another reviewer

```sh
python3 "$study/review.py" --out "$HOME/pelican-pact"
python3 "$study/receive.py" "$HOME/pelican-pact" "$study/question.json" "$study/replay.json"
```

The full reconstruction uses several GB of RAM. Open **pact.html**
in that new folder and use **Open question** with
[question.json](pact-study/question.json). Inspect the same response
with the other display, compare its repeat, and follow the two
answers shared with the crew. Choose **Follow the debate** and click
a round to see the two concessions, the author’s rewrite and each
vote. Use **Ask about this** to save your own question.

Try [replay.json](pact-study/replay.json). It compares the recorded
rules to a single veto, a joint request for more work and a limit
of four rounds. In **Replay rules**, pin a replay, change the rules
and choose **Ask about replay**. Each view keeps its own rules and
filters. The example list helps find stories within a selection.
Only the room, shared display and text identity filters affect the
totals. A saved turn can be outside those totals. Check your words
before sharing. A saved question omits private writing and search text.

```sh
python3 "$study/review.py" --story 461 --keep single --poll both --cap 4
python3 "$study/review.py" --question "$study/replay.json"
```

A path stops at the first unsupported inputs. For instance, swapping
which replies reach both workers calls for two new challenges.
If a veto changes the winner, two new responses are needed even
when the text is identical. No new model answer is invented.

The [investigator](pact-study/investigator.json) and
[second reviewer](pact-study/independent.json) disagree about when
workers should see the check. Copy both files, change the selection,
citations or interpretation and use `review.py --drafts LEFT RIGHT`.
Each assessment has its own digest. The observations stay fixed.

## What reached the author?

The original ten rooms wrote 100 complete stories each. These 54
crews reopen the last [Inquest](inquest.md) proposals. The stopping
polls help select the last proposal. The original votes and senior
decisions on that proposal stay outside the new worker inputs.

Both displays include the incumbent, two demands, the negotiated
terms and the proposed book. Card adds the two requested positions
and the changed positions, or a missing check. The critic and
defender vote twice per display in one shuffled batch. Only their
first scheduled votes and reasons from the crew’s assigned display
enter the exchange. The card itself stays out.

The workers challenge one another and respond. The author bargains.
Each peer and a worker mediator vote. Two KEEP votes retain the
incumbent. Otherwise the proposal advances. The crew now develops
the winner through four to seven rounds.

In each round, the critic questions a scene and the defender names
one to protect. After mediation the defender can release that
demand. The critic can insist or yield. The author sees both replies,
proposes a complete book and can reject either demand. Both workers
argue opposite sides before voting again with the mediator. At
round four either worker can demand another round. At rounds five
and six both must ask. A blind worker chooses between the initial
winner and the last advanced draft. Supervisors question workers
only after all crews finish. Recommendations stay advisory.

The ledger preserves earlier rounds. The current discussion sees
the opening exchange and most recent round. Each turn has a fresh
client invocation and explicit inputs. Direct handoffs, dispatch
controls and indirect dependencies answer different questions.
The client record leaves delivery, interpretation and influence open.

## Check the evidence

```sh
python3 "$study/check.py"
python3 "$study/challenge.py"
bash "$study/trace.sh"
python3 "$study/scale.py" --history "$HOME/pelican-pact/history.jsonl" --spool "$HOME/pelican-pact"
```

The first two checks need only Python. They withhold one answer,
restore it and add a late duplicate. They compare the incremental
reader with a fresh calculation, including the incomplete
[Commons Pool](../java-formal-verification/pool-status.md) menu
experiment. The [interaction comparison](../../engine/python/inference.md#did-the-menu-change-both-models-choices-equally)
holds the other factors fixed. It preserves measured answers and
allows either outcome for each missing choice.

The last two commands use the release `itl` on PATH. The first
records two local selections from one file and compares their
declared inputs. The historical votes supply separate evidence of
matching client inputs. The second follows paths through the critic
and around that vote, excluding dispatch controls. Hold both
workers’ answers fixed to see how the card could reach their
opponents. Add `--binary itl` to a question in `review.py` for
direct evidence and paths through the card.

[Plan](pact-study/plan.md) · [Independent reading](pact-study/reading.md) ·
[Scheduler](pact.py) · [Verifier](pact_review.py) · [Results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
