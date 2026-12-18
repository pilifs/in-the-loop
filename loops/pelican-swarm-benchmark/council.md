# Should the author reopen an earlier argument?

Start with the [writing rooms](rooms.md). Ten rooms wrote 100 complete stories
each, debated them twice and voted on competing revisions. **Branch immediately
after that vote**. Every story comes back, including 900 the old election would
have discarded. The workers and first two rounds keep their original identities.
The election, later conversations and old supervisor opinions stay out of
these new prompts.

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

## Try another voting rule

Open **Try another voting rule** to change the policy for the entire population.
Set the rule for unchanged words, the rule for replacement words and whether to
keep the other edit when it alone passes. Inspect a changed story and its
recorded election. Save the replay to compare the selected sources, the
changed texts and the list of elections that would need new answers. The story
ledger continues to show the actual decisions.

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
