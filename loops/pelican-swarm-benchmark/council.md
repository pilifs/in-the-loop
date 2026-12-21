# Should the author reopen an earlier argument?

Start with the [writing rooms](rooms.md). Ten rooms wrote 100 complete stories
each, debated them twice and voted on competing revisions. **Branch immediately
after that vote**. Every story comes back, including 900 the old election would
have discarded. The workers and first two rounds keep their original identities.
The election, later conversations and old supervisor opinions stay out of
these new prompts.

## Try the completed comparison

From the repository root with Python 3.11 or later, use a fresh output directory.

```sh
study=loops/pelican-swarm-benchmark/council-study
python3 "$study/review.py" --out "$HOME/pelican-council"
python3 "$study/readings.py"
python3 "$study/challenge.py"
```

Open **council.html** locally. Start with **0002**. The same voter picked
Bare twice in one order and Recall in the other. Now try **0001**. The vote
changed even when the order stayed the same. Use **Switched only on reversal**
to find similar cases and **Asked to clarify** for the follow-up questions.

The review checks both source tables, their ordered histories and two
assessments. It writes the page, the ledger, the discussion and 72 policy
totals. See [results and limits](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
for the interpretation.

## Replay three editorial choices

Open **Try another voting rule** on the page. This uses all 1,000 stories.
Choose one rule when the echo stays the same, another when it changes,
and whether to protect a passing alternative. To run the comparison on the command line, use

```sh
python3 "$study/review.py" --unchanged agreement --changed bare --guard \
  --out "$HOME/pelican-alternate"
```

* **forward**, **reverse** and **same** take the corresponding worker vote,
  with Bare as the fallback on an unreadable choice.
* **agreement** takes Recall only when all three votes pick it.
  **bare** and **recall** always take that version.
* **guard** switches to the other version only when it alone passes the
  echo check. It never adds Copy to the ballot.

Read `policies.json`. Each story has a recorded source and a proposed one.
Changing the source ID can leave the manuscript text identical. Only a changed
text requires a new worker election, since voters see the texts alone.
The `unsupported` map lists those elections and the stories that changed
their inputs. The replay stops before any election. It never assumes a later
debate including the reasons would be unchanged.

The recorded decisions remain visible. **Inspect edit** opens a changed
manuscript. **Recorded election** opens the vote that would need to be
repeated. Save the proposed replay to compare it with another reviewer’s.

## Check the order and the reply separately

With a matching `itl` executable on PATH, run the first two commands.
The third uses just Python. The head pins the public ledger.

```sh
python3 "$study/inputs.py"
history="$HOME/pelican-council/history.jsonl"
head=17775574117915d27307493ff3abded36bc17f00faf1337c9f8f06c8f4558f98
python3 engine/python/itl_inference.py "$history" --pin "$head" \
  --align prompt/forward-1 prompt/reverse-1 --align prompt/forward-1 prompt/same-1
python3 engine/python/itl_inference.py "$history" --pin "$head" --directions \
  --patterns '{"kind":"ballot","by":["story"],"arm":"stage","arms":["forward","reverse","same"],"measure":"picked","where":{"distinct":true}}'
```

The first ballot comparison gives positions `[1,0]` and the second gives
`[0,1]`. In the last command, change `picked` to `position`. That asks
which slot the worker favored, an entirely different comparison. Drop
`--directions` for the actual stories and all gaps.

Use **Ask a reviewer** to share a fragment or save an assessment draft
from the current scope. It can cite a turn outside the match list. To check
the draft locally, use the emitted command from the repository root, with
the correct paths to the saved inventory and draft. See [compare two
reviewers](../../engine/python/inference.md#compare-two-reviewers) to verify and
compare pinned returns. Sharing a private page or a question containing a
quotation could disclose private writing. The text-free page and its link
fragments omit those texts.

## Follow one story

The [measurement plan](council-study/plan.md) describes the comparison.
In **council.html** choose any group of authors and click a count. Pick a
story, then an edit, a vote or a later turn. Open any input and check who
supplied it. The private page also displays the manuscripts and arguments.

* Before seeing the current echo rule, the author can ask to read either the
  story logic or the rhythm debate. The request stays on file. Only Recall
  receives the requested objection and reply. SKIP and unreadable choices
  both leave the earlier exchange out. The count separates those cases.
* Bare and Copy receive the same selected edit and its reason. Recall gets
  that too. All three get the same writing task. Half of each room has a new
  echo word and must avoid the previous one. Each text should have twelve
  nonempty spreads separated by bars, with the word in the first and last
  only. We count whole words after case folding. Movement counts spread
  positions whose word sequences changed, including added or dropped positions.
* The reader compares Bare with Recall, seeing only their texts. The schedule
  randomizes which comes first. One reading swaps them. Another repeats the
  first order. All three are interleaved. Names describe the comparison,
  independent of which process finishes first. Equal texts cannot tell us
  about preference. Identity codes label exact texts in Bare, Copy, Recall
  order. For example, 121 means both stories offered to the reader were
  identical even though Copy was different.
* The original order controls which text goes into the worker election. An
  unreadable vote defaults to Bare. One story per ten advances. Every winner
  enters at least two more full debates with both versions, the three readings,
  the chosen text and the history of earlier arguments. A critic challenges,
  a defender answers, the author rewrites and the reader votes again.
* A fifth through eighth vote of AGAIN extends debate. For an unreadable vote
  the same worker gets one chance to clarify. A second unclear reply ends the
  debate. The ninth vote cannot extend it. Only then do supervisors question
  participants and judge readiness. Each supervisor nominates one manuscript
  even if none seemed ready. A department head picks from nominations, another
  department challenges that decision, and the original head replies. Two
  executives independently consider eight finalists. An unreadable numbered
  election defaults to the first option except in executive advice, where the
  recommendation stays unknown.

The clients are fresh on each invocation. A continuing worker sees the ledger
entries supplied on its path. A ballot, a selection rule and a measurement
taken afterward have separate records. The rule applying to the author is
not necessarily in the critic's prompt. These measures cannot resolve reader
preference, the author's intent, provider delivery or effects of timing and
shared caches.

## Verify another run

Only `council.py run` launches live model calls. It first checks the earlier
rooms directory at its pinned lock. Set `rooms` to that private directory
and `previous` to its completion digest. Use a new private root and the
same prepared kit. The maximum is 10,266 new posts and 11,292 attempts with
the default retry budget. The client stops on authorization and provider limits.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
root=$(mktemp -d "$TMPDIR/council.XXXXXXXX")
loop=loops/pelican-swarm-benchmark
python3 "$loop/council.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/council.py" run --parent "$rooms" --pin "$previous" \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --root "$root/live"
```

Use the new **Council** completion digest as `completion`. The verifier
checks both locks, the earlier ledger pin, the turn schedule, the exact
prepared inputs, retries and outputs. Keep the attempt ledger and the page
containing private text inside the private review folder.

```sh
python3 "$loop/council_review.py" "$root/live/council" --parent "$rooms" \
  --pin "$completion" --private --out "$root/review"
```

With just the text-free tables, use the **Table** digest as `table`.
A recipient can check the referenced parent bytes, regenerate the schedule
and repeat the calculations, subject to the counts and votes reported by
the exporter. Neither source table contains the creative writing.

```sh
python3 "$loop/council_review.py" "$root/review/council.csv" --parent "$root/review/posts.csv" \
  --pin "$table" --out "$root/recipient"
```

The public ledger keeps the prior inventory as a prefix. For example,
`prompt/recall-0` lists the inputs to the first author's new edit,
`post/recall-0` adds the dispatch controls and `recall-0` records the
offline comparison. The request also groups the Bare and Copy results during
analysis. Neither prompt received that request. The old conversations
remain addressable, even when they did not supply an input on this branch.
