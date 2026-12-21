# Did opening the dispute help?

The author of story 0086 declined the offer to see the critic and
defender's original arguments. A rewrite came back identical to the
starting story. The same reader received identical inputs and answered
NO on the original, YES on the rewrite. Both versions passed the word
check. What changed?

## Look at one story

Use Python 3.11 or later at the repository root. Choose a new directory.

```sh
study=loops/pelican-swarm-benchmark/hearing-study
python3 "$study/review.py" --story 86 --out "$HOME/pelican-hearing"
python3 "$study/challenge.py"
```

Open **hearing.html** locally. No model, account or server is needed.
Search for **0086** and open round one. Pick a version or a judgment to
follow its inputs. Look for **Same reader input, split grades** to find
other disputes like it. Both initial prompts matched byte for byte and
neither reading was retried. We can rule out changes to the text or
prepared question here. We cannot see provider state or what influenced
the answer. Try **0189** for the reverse.

**Same writer input, split grades** asks a different question. Each crew
made three whole revisions. Memo got the mediator's recommendation,
manuscript and a literal check of that version. Push also got both sides
of the dispute. Link repeated Push if the author asked to open the
arguments and Memo otherwise. The initial inputs to those two writing
calls matched. Their outputs can differ. Retries add a format correction.

Try **0491** and **0544**. Both authors asked to open the dispute and
every version passed the word check. On 0491 the reader credited only
the two revisions with the original arguments. On 0544 only the unchanged
story and Memo earned YES. Now filter by author model. No Haiku author
opened the dispute in the first round. The ten rooms started with 100
complete stories apiece. This [plan](hearing-study/plan.md) continues
200 of them after two to five [board debates](board.md). The other 800
are available outside the hearing.

The reader considered the same objection against each version in a
separate fresh call. The next ballot asked which of three anonymous
edits a family might want to read again. It did not include the unchanged
story or any verdicts. These are model judgments. Counts of changed
spreads use sequences of case-folded word tokens at the same position.
A pass requires twelve nonempty parts, the required word in the first
and last only and no forbidden old word. These tests say little about
the story's appeal. See the [results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md).

## Challenge a reading

The page compares the investigator's selection with another reviewer's
challenge. Change the filters, select a contrary case and export a
question or an assessment draft. A question includes a fragment the
recipient can append to the same page. Check free text before sharing.
Recompute your comparison and the other reviewer's over one pinned
inventory with

```sh
python3 "$study/review.py" --drafts "$study/independent.json" draft.json --out "$HOME/pelican-reply"
```

**discussion.json** preserves the selected cases, exclusions, unresolved
grades, changes of membership, paths to the cited fields and both
interpretations. Reviewer names are self-declared. Anyone can use
`from review import load` in the study directory to get the ledger and
the page data. Try a new comparison with the [Python reader](../../engine/python/inference.md).

```python
from review import load, QUESTION
h, data = load()
print(h.watch_patterns(**QUESTION, where={"round": 1, "request": "SKIP"}).directions())
print(h.watch_patterns(**dict(QUESTION, measure="passed")).directions())
```

## Replay three decisions

```sh
python3 "$study/review.py" --access never --extend consensus --cap 3 --out "$HOME/pelican-replay"
```

**policies.json** includes counts for all 27 combinations and one
detailed replay. Keep asking the author. Use the request as recorded
(`optional`), `always` show both arguments or `never` show them on Link.
After two rounds let `either` worker demand more, require `both` or keep
talking until two explicit DONE votes (`consensus`). Cap the discussion
at two, three or four rounds.

A new Link input needs a fresh rewrite. The matching fixed route gives
a comparison, never a replacement. Continuing a stopped discussion
requires a new challenge. Shortening one can change the two manuscripts
in the next worker ballot. Reuse that ballot only if both final versions
survive. Count literal passes and YES votes only among known finals.
The replay ends at these ballots. A new panel is outside its scope.

## Follow a particular path

With a matching release build of `itl` on PATH, use

```sh
python3 "$study/routes.py"
python3 "$study/scale.py"
```

The first command checks the route through each author's request and the
route around it. It also replays a late observation and repeats the path
comparison on the [Java study](../java-formal-verification/pool-status.md).
The second times two million comparisons on offset copies of this same
ledger. For a single example run the following in the study directory.

```python
from review import load
h, _ = load()
with h.native() as index:
    q = [("post/letter1-85", "post/lookup1-85", "post/link1-85")]
    print(index.bypass(q))
    print(index.bypass(q, exclude_labels=["dispatch control"]))
print(h["prompt/link1-85"])
```

The suffix uses zero-based story numbers. The memo reached the author
directly. It also went into the decision that routed Link. Excluding
dispatch leaves the direct path. Inspect the prompt to see what the
client was given. The lookup answer was withheld from the rewrite, then
entered the shared worker history for discussion.

## Private reproduction

Only the explicit live run starts clients. Use the original kit, the
private board lock digest and four prior directories, all outside the
checkout. The run allows 11,666 contributions before retries and 12,832
total client calls. Each has at most 90 seconds.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/hearing.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/hearing.py" run --kit "$kit" --root "$root/live" \
    --parent "$board" --pin "$board_lock" --clinic "$clinic" --council "$council" --original "$rooms"
```

Supply the resulting lock digest to the offline verifier.

```sh
python3 "$loop/hearing_review.py" "$root/live/hearing" --pin "$hearing_lock" --parent "$board" \
  --clinic "$clinic" --council "$council" --original "$rooms" --private --out "$root/checked"
```

Keep client files, **attempts.jsonl** and **private.html** private.
The five public tables omit all writing and arguments. They preserve
anonymous version identities within each dispute. Public readers rely
on the observer for those identities and the counts. Only the private
verifier recomputes them and checks the exact bytes of each attempt.
