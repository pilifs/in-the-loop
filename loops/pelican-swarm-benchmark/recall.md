# Would one more debate change the book?

Start with story **0211**. The same critic asked for another rewrite
twice. With the older reviews added, both workers said DONE. The
defender had already switched on an unchanged input.

```sh
study=loops/pelican-swarm-benchmark/recall-study
python3 "$study/review.py" --quick 211
python3 "$study/review.py" --story 211 --out "$HOME/pelican-recall"
```

The first command needs only the reader and the pinned top table.
The second reconstructs all earlier contributions in the public study.
Open **recall.html** in the new folder. Select a vote to see the
ordered messages, where each came from, the decision it governed and
later uses. The page works offline. The public copy withholds writing,
private arguments and raw client messages. Only the private observer
can compare those bytes. The record ends at the prepared client input.

* Switch to **0084**. The two branches went opposite ways on whether
  to keep debating. Neither mediator secured any extra evidence.
* On **0347** the critic wanted to change spread ten and the defender
  wanted to protect it. They disagreed for three rounds. The second
  rewrite changed that spread and reused wording from both sides.
  The third returned exactly the same manuscript. Both voted DONE
  and the supervisor recommended it.
* Choose **Matches from 2+ roles**. Expand a revision to find which
  arguments shared new wording with the subsequent book. Compare the
  previous draft and check. Look also at **Rewrite repeated the text**.
* Open **Did moving the choices help?** to compare aggregate response
  counts under the current filters. Select **Explicit vote switched
  at End** to see cases where both readings supplied an answer.
* Open **Would a reminder change these answers?** under either branch
  to see fresh readings of the same decision. The original request
  and any packet it actually opened stayed fixed for both speakers.
* Use **Interpretations** to inspect two assessments and their sources.
  **Ask a reviewer** saves the current question, filters, inventory and
  turn. Share the fragment with a reviewer who has the same page.
  Review your own question before sharing it. Keep the private version
  with authorized readers.

## What entered the new discussion

Each of ten writing rooms began with 100 complete stories. Of 1,000
manuscripts, 200 reached the [appeal](appeal.md). This study follows
the 100 whose earlier crew saw one review. Keep both [Forum](forum.md)
branches. Hold kept the lead review and Open added the other three.
Those readings concern a version **older** than the first Forum edit.

The [plan](recall-study/plan.md) returns to the third edit. It gives
the mediator the last six entries through that manuscript and the two
Recent reactions from Focus. These were experimental answers on the
earlier ledger. They entered new requests for the first time here.
No senior advice, unfinished rereading or later draft was added.
The new mediator can request the four reviews with the relevant text
and question, request the first debate with its two texts or pass.
An unclear request opens nothing and remains distinct from PASS.

Every critic and defender answers three times. Short and Echo start on
identical prepared bytes. Linked prepends the six requested entries if
any. Slots name conditions, independent of completion order. A retry
can add a correction. Only Linked enters the continuing worker ledger.
Either MORE or an unclear reply reopens debate. Both must say DONE to
stop early. The critic challenges, the defender replies, the critic
responds, the mediator weighs both arguments and the author rewrites
the entire manuscript. They vote again. Each side can get three extra
rounds. A reply is clear only if the entire trimmed, uppercased choice
is an allowed answer. Counts include all other responses.

A fresh blind vote chooses from four shuffled slots. Both third drafts
and both stopping versions remain eligible even when their texts
coincide. The identity string labels equal texts by first occurrence
in Hold 3, Open 3, Hold final, Open final order. An unclear selection
routes to first and remains unclear. A supervisor questions a worker,
hears a reply and issues a recommendation. Supervisors nominate books.
Department heads select, challenge one another and answer. Executive
advice cannot authorize publication.

The literal check counts spreads, required uses of the word at the ends
and forbidden uses elsewhere. Movement compares case-folded word tokens
within corresponding spreads. Exact repetition compares whole choice
strings. The overlap check starts with distinct three-word sequences
in the new manuscript. It scans supplied posts in order, counting each
sequence only at its first occurrence. It reports the counts for the
four latest arguments before the rewrite. It uses both choice and
reason, ignores case, keeps fields and pipe-separated spreads separate
and excludes earlier matches. The check excludes task and assignment
prose. It can miss paraphrases and count coincidences. The critic
speaks twice but counts as one role.

## A reminder changed the decision

Open **Did moving the choices help?**. In 600 calls per condition, an
unchanged repeat gave 234 clear answers. Adding the allowed choices
before the evidence gave 480. Moving the same sentence to the end gave
600. Among 301 worker votes clear in both reminder conditions, 66
switched from DONE to MORE and 21 went the other way. Both workers on
**0965 Hold** switched from MORE to DONE. Both on **0021 Open**
switched from DONE to MORE.

Of 136 branches originally continued without a clear request for more
work, 75 had two explicit DONE votes on the later End task. Those
branches produced 192 rewrites. A clarification step is worth testing
before authorizing another round. The 192 are historical work on those
branches. This experiment cannot tell which edits a different process
would save or lose.

## Change three settings

```sh
python3 "$study/review.py" --story 211 --vote short --rule either --cap 2 --out "$HOME/pelican-variant"
python3 "$study/challenge.py"
python3 "$study/check.py" --binary core/engine/target/release/itl --scale
```

**policies.json** lists 45 scenarios and each selected story. The page
always displays the observed run. The alternative holds the written
ledger fixed, including the original Linked posts. Change only which
pair controls the first continuation (linked, short or echo), when
to extend (clear requires two DONE to stop, either continues on one
MORE and both requires two MORE), and the extra round cap (0 to 4).
The replay identifies the first new argument on each unsupported
branch or the first ballot with a different lineup. No later outcome
is supplied for that story. Reuse requires the same ordered sources,
even when two texts happen to match. This is a calculation on saved
responses. Changing what workers actually receive needs fresh calls.

Run **challenge.py** to compare decisions by crew and try the same
reader on [Commons Pool](../java-formal-verification/pool-status.md).
Copy [one assessment](recall-study/investigator.json) and change its
filter, citations and interpretation. Pass two paths with
`--drafts LEFT RIGHT` and a new `--out`. **discussion.json** contains
both replayed searches and their differences. Each assessment binds
the complete debate revision before the [reminder experiment](recall-study/placement.md).
The exported **history.jsonl** adds the later experiment, preserving
that prefix. The reminder test compares the unchanged input with the
same additional sentence before the evidence and after the final
format instruction. No new vote enters the recorded debate.

```python
from review import load, QUESTION
h, data = load()
watch = h.watch_patterns(**QUESTION, where={"retrieved": True})
for item in watch.coverage()["coverage"]:
    print(item["pattern"], item["cases"], watch.case(item["example"]))
print(h.trace("decision/holdlinkedcritic-210"))
```

Run this from the study folder. Replace the filter with
`{"request": "?"}` to include only unclear requests. Replace the
measure with `clear` to count exact decisions. The optional native
check in **check.py** follows sources through and around the third
manuscript, excludes routing-only links and aligns direct inputs.
Omit both options to check incremental updates alone. Scale copies
the measured votes across 24 independent shards with whole cases
and checks each against a fresh reconstruction. It adds no live data.

## Check or run the private sessions

Use existing private directories from [Focus](forum.md#private-recordings).
Each pin is the SHA-256 of the corresponding completion lock. Set
`work` to private scratch outside the checkout. The first two commands
that run Python verify existing recordings without a model. The private
page includes the original writing. Do not distribute the directory.

```bash
loop=loops/pelican-swarm-benchmark
prior=(--focus "$focus" --forum "$forum" --appeal "$appeal" --hearing "$hearing" --board "$board" --clinic "$clinic" --council "$council" --original "$rooms")
python3 "$loop/recall_review.py" --source "$recall" --pin 12951aa149482bb6114d95f5d6d99ed958991d6b0f3d98bc2d46df0a8fb18b1d "${prior[@]}" --private --out "$work/checked"
python3 "$loop/placement.py" verify --root "$comparison" --pin c81fac59978fab896ecdbc2ebd7601c4d066a62d5a928809688af7e51665da34 --recall "$recall" "${prior[@]}" --out "$work/rechecked"
```

These next commands **spend model capacity** and need the original
pilot kit, fresh paths and the authorized roster. Use the new lock to
verify each new recording. Recall runs on the inherited Luna worker
seats, all supervisors, the Sol heads and Astra. Placement uses only
the original Luna seats. No new Claude call is needed. Both scripts
recheck their predecessors before any fresh work.

```bash
scope=(systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720)
"${scope[@]}" python3 "$loop/recall.py" --kit "$kit" --root "$work/live" --workers 200 --pin 2cf9c4e152968f20b7ceed9fad47c2e292533b5a2d8001326c372861da96300d "${prior[@]}"
recall="$work/live/recall"
pin=$(sha256sum "$recall/lock.json" | cut -d' ' -f1)
"${scope[@]}" python3 "$loop/placement.py" run --kit "$kit" --root "$work/comparison" --workers 160 --recall "$recall" --pin "$pin" "${prior[@]}"
```
