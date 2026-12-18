# When both workers want to stop

On **0503**, the critic and defender each voted to keep a book.
When they received the earlier voters’ reasons, both voted to
bring back the rejected manuscript. Each repeated answer agreed
with the first one. The two manuscripts had **identical text**.

Start in the repository root with Python 3.11 or newer.

```sh
study=loops/pelican-swarm-benchmark/recess-study
python3 "$study/quick.py" 503
python3 "$study/quick.py" 680
python3 "$study/quick.py" --summary
python3 "$study/rounds.py" --after 4
```

Three small files suffice for the quick commands. Take [the reader](recess-study/quick.py),
[the table](recess-study/recess.csv) and [the index](recess-study/selection.json)
together. Add [rounds.py](recess-study/rounds.py) for the fourth command.
A text number identifies the entire manuscript within
one story. Numbers in parentheses point to lines in a source table.

## Follow a change

The previous [Reserve study](reserve.md) required at least four
rounds. Seventeen of 54 crews had already voted together to stop.
We went back to their first such vote. Workers received the same
two manuscripts and the same five decisions. **Marks** included
only the choices on those decisions. **Notes** added the reasons.
The original writing notes stayed with both books in both versions.

Read across each worker’s two copies to check what happened on a
repeat. Compare the two versions to see what changed in their inputs.
For **0189**, both first votes moved the other way from 0503.
Inspect the defender’s repeat. Each invocation starts fresh with
an explicit handoff. We can check what the client prepared.
Provider delivery, caches, internal reasoning and cause stay open.

On **0680**, everyone originally voted to keep the incumbent.
Find the new critic and mediator votes that brought back the
rejected book. Only one pair of first responses went into the
debate. Neither blind reading of the earlier work could steer it.
Workers answered challenges and voted on each complete rewrite
before supervisors saw any submission.

## Check a reader’s preference

The anonymous reader saw the opening manuscript against the book
at the early stop, then in a separate comparison against the one
at the end of Reserve. Requests ran in shuffled order. Each pair
appeared twice in each order. A choice of the first position has a
different meaning when the books trade places. If both texts were
identical, the slot choice tells us little about a preference.

```sh
python3 "$study/quick.py" 530
python3 "$study/quick.py" 989
python3 "$study/quick.py" --summary --minimum 4
```

At three votes out of four, five crews favored the early slot
and four favored the late one. Require all four and the totals
become two and three. Look at the individual ballots before
choosing a rule.

The late comparisons on 0530 and 0989 split two votes each way. On 0530 every
vote chose the second position. On 0989 the reader switched
positions on the repeat in each order.

## Ask another reviewer

With several GB of memory and space, reconstruct the complete
public history into a new folder. The tables omit private writing.
All these steps work offline.

```sh
out="$HOME/pelican-recess"
python3 "$study/rebuild.py" "$out"
python3 "$study/ballots.py" "$out/ballots.jsonl" --group new
python3 "$study/challenge.py" "$out/compact.json"
python3 "$study/receive.py" "$out" "$study/question.json" "$study/replay.json"
```

Open **recess.html**. Choose **Open question** and select
[question.json](recess-study/question.json). Inspect the two
requests on 0503. **Check the counts** to change the evidence
you consider. Pin one turn, visit another and choose **Ask a
reviewer**. Check your own words before sharing the question.
A saved view retains the filters and history revision. The example
filter only changes navigation. Room, shared version and manuscript
filters also change the totals.

[Replay](recess-study/replay.json) changes three rules on 0680.
One vote can block a rewrite, both workers must ask for another
round and the debate ends at round four. The veto applies even
at the opening. This would change the manuscript in the very next
request. A new response would be needed there. The original
responses and the earlier decision remain accessible.

```sh
python3 "$study/review.py" --story 680 --keep single --poll both --cap 4
python3 "$study/review.py" --drafts "$study/investigator.json" "$study/independent.json"
```

Copy and edit either assessment to offer a different interpretation
or selection. Keep citations to recorded fields. The reader computes
a separate digest for the changed assessment. See the [independent
reading](recess-study/reading.md) and [threshold comparison](../../engine/python/inference.md#do-both-workers-have-to-ask)
for the transfer to Commons Pool.

With a built `itl` on PATH, record a fresh local analysis or check
the paths through which earlier votes could reach the supervisor.

```sh
bash "$study/trace.sh"
python3 "$study/scale.py" --history "$out/history.jsonl" --spool "$out"
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

[Experiment](recess-study/plan.md) · [Independent prediction](recess-study/forecast.md) ·
[Results and limitations](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)

## Run from an authorized private history

Only the live scheduler needs accounts and the private kit. The
private verifier needs the captured files. Each parent flag takes
the directory with that stage's lock. The original stage is the
writing rooms. Use a new root outside the checkout. In Bash with
`parents` set to the directory containing the named stages, use
the following for a **new live run**. The roster is inherited.
Each request starts a new client. Answers and stopping points can
change.

```bash
loop=loops/pelican-swarm-benchmark
lineage=()
for stage in reserve rivals pact inquest witness recount duet crossing \
  quorum caucus charter accord petition treaty exchange placement recall \
  focus forum appeal hearing board clinic council; do
  lineage+=("--$stage" "$parents/$stage")
done
lineage+=(--original "$parents/rooms")
umask 077
systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 \
  -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3900 \
  python3 "$loop/recess.py" --kit "$kit" --root "$new_root" --workers 108 \
  --pin "$reserve_lock_sha256" "${lineage[@]}"
```

For offline verification of the new run, take the Recess lock
digest from the receipt, keep the same parent flags and choose
a new private output folder. The verifier checks the earlier
locks, captured requests and response bytes. Its private page
includes creative work. Keep it and the attempts file private.

```bash
python3 "$loop/recess_review.py" --root "$new_root" --out "$private_output" \
  --pin "$recess_lock_sha256" "${lineage[@]}"
```
