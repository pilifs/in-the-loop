# Why did the same reader change its mind?

Open a story with Python 3.11 or later. The six public tables include no
manuscripts and require no client, server, account or network.

```sh
study=loops/pelican-swarm-benchmark/appeal-study
python3 "$study/review.py" --story 257 --out "$HOME/pelican-appeal"
```

Open **appeal.html** in that new directory. On **0257**, Haiku 1 said
NO. Haiku 2 said YES. The crew saw the NO. Critic and defender chose
the same spread, 11, to change and to keep. The author kept every
character. Haiku 1 then said YES on the same prepared question and text.
The record rules out a change of manuscript, reader seat or initial
input. It cannot resolve sampling, delivery or provider state.

- Click a reading. Follow the inputs to the fixed question and the
  manuscript. Expand the later uses to see which reviews reached the
  debate. Search **0491** for a reversal the other way.
- Compare **0274**, the rival to 0257. Both Haiku readers voted YES,
  both Luna readers NO. The crew saw all four. The rewrite changed every
  spread and lost the required word in the opening.
- On **0519**, compare the missing start with the failed Haiku attempt.
  Select **Ask about this** to save a question with a link into the
  same inventory. Share the public page. Keep private pages and writing
  on the machine. Review your own free text before sending it.

## What remains open

Ten rooms began with 100 complete stories apiece. This branch reopens
200 crews before the previous [hearing](hearing.md) duels. It carries
the earlier worker debates but excludes senior advice. A worker sets
one test about the emotional cause of the ending. Two fresh calls per
model get the question with its rationale and the story alone. For
each pair of rival stories, one crew sees a single review and the
other sees four in random order. A critic, defender and mediator argue
in sequence. The author gets the growing ledger, story and literal
check, then rewrites twelve scenes. The same seats read the new version
in fresh calls. The [plan](appeal-study/plan.md) requires two revisions
and lets workers request a third before a ballot and senior review.

A provider limit stopped this run during the first rereading. All
200 edits exist. Of 800 planned new readings, 280 returned, one of those
was unclear, eight attempts failed and 512 slots have no recorded
attempt. No new reviews entered worker inputs. No second revision or
supervisor decision exists on this branch. The starting comparison is
complete. A change in reader approval after two edits remains unknown.

## Try another policy

```sh
python3 "$study/review.py" --lead assigned --panel cross --expand agree --out "$HOME/pelican-variant"
python3 "$study/challenge.py"
```

**policies.json** contains summaries of all 45 combinations. The chosen
one also lists each proposed disclosure, the first changed request on
each path and the missing rereadings for reusable edits. The page always
shows the observed run.

| Setting | What changes at the first debate |
|---|---|
| `--lead` | Keep the first slot (`assigned`), choose its same-model partner (`repeat`) or the same-numbered slot on the other model (`cross`). |
| `--panel` | Keep the assigned count, show `one` or `four`, or pair the lead with `repeat` or `cross`. |
| `--expand` | Keep the panel (`never`), show all four on disagreement (`split`) or on clear agreement of at least two (`agree`). |

Showing all four keeps the selected lead first and preserves the earlier
order of the remaining slots. A changed sequence needs a new critic
response even if the votes agree. Holding the answers fixed measures
visibility. It cannot predict new arguments, revisions or saved calls.

The two-model pair exposes 111 of 148 starting disagreements. Revealing
the other two on agreement exposes all 148 using 578 displayed reviews.
This follows directly from the rule. The 111 splits were already
visible and every other case got four reviews. The [independent review](appeal-study/selection.md)
asks whether two might suffice despite those 37 misses.

## Ask your own question

In the study directory, inspect a reader pair even when the rest of a
case is missing.

```python
from review import load, QUESTION
h, data = load()
w = h.watch_patterns(**QUESTION, where={"version": 1})
print(w.pairwise([("h1","h2"), ("l1","l2")]))
print(w.case({"story":"story-0257", "version":1}))
print(h["reading/h11-518"])
```

The slot prefix denotes Haiku or Luna, then the seat number and version
(0 or 1). The final number is the zero-based story index. Read
`reading/` for the planned slot, `prompt/` for a prepared input and
`post/` for the result. A gap can have a prompt if an attempt failed.
Links to planned inputs alone do not establish that a request was made.
Exact manuscript identity compares whole strings. Changes by spread
compare case-folded word tokens. Literal checks concern structure and
the edition's word rule. Neither measurement evaluates the story.

Copy [investigator.json](appeal-study/investigator.json), change the
reviewer, citations, question filters and interpretation, then run

```sh
python3 "$study/review.py" --drafts my-review.json "$study/independent.json" --out "$HOME/pelican-discussion"
```

**discussion.json** includes the two checked returns, their respective
selections, exclusions, unknowns, changed membership and citation sources.
The reviewer names are self-declared. The ledger remains unchanged.

Run `python3 "$study/check.py"` for incremental versus fresh counts. Add
`--binary core/engine/target/release/itl` for 1,600 checks of which judgments
reached the author by way of the critic and by another path. Add
`--scale` for a million projected readings in 25 independent shards,
including repeated copies of these cases. This measures analysis work.
The number of real judgments stays fixed.

## Private verification

The original recording requires the five prior private directories.
The interrupted snapshot pin covers the contract, event log, resources
and sample hashes. No completion lock was issued. Use a new destination
outside the checkout. Keep the output directory private.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/appeal_review.py" "$root/live/appeal" --interrupted \
  --pin ec03696040642c74e12b3fa4a55b60612fe98854bb94b864e193a3b65740cc5f \
  --parent "$hearing" --board "$board" --clinic "$clinic" --council "$council" \
  --original "$rooms" --private --out "$root/checked"
```

The interrupted reader requires a recorded runtime failure during
the first rereading. For a completed recording omit `--interrupted`
and use its completion lock digest. The verifier checks ordered fields
and actual client input bytes, including corrections on retries, and
recomputes text identities and word checks. The public reader trusts
the private observer for those measurements.

A later trial needs fresh evidence of Claude capacity for a full wave.
Use a fresh root and new assessment pins. Only the explicit run starts
model clients. The plan allows 7,666 contributions and 8,432 attempts.

```sh
python3 "$loop/appeal.py" plan
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- \
  timeout 3720 python3 "$loop/appeal.py" run --kit "$kit" --root "$new/live" \
  --parent "$hearing" --pin "$hearing_lock" --board "$board" --clinic "$clinic" \
  --council "$council" --original "$rooms"
```
