# What happened when the reviewer could ask?

[Open the saved trial](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md) ·
[Question set before dispatch](access-study/plan.md) · [Independent challenge](access-study/challenge.md) ·
[Try the same question on Java](../java-formal-verification/pool-status.md)

Start with **Offer while rating** and **Ask first**. Each pair covers the same pitch, edit,
rewrite and requested reader model. The two readers can ask for the reason behind the edit
or the author's reason for the rewrite. The first reader can also settle immediately. The
second makes the lookup decision on its own turn. The bars count what the adapter actually
put into the scoring prompt. A preset reason also counts as shown.

Select **A reader requested evidence**. Find a case where the reader asked for the peer's
reason. Compare that score with **Always peer**. The initial scoring prompt was identical.
A different verdict gives a reason to be cautious about attributing the difference to what
the reader asked for. Check the action and condition separately. **X** means the reader saw
no explicit condition. A negative on either question yields a negative verdict. An action
rated yes with condition Y or X gives yes. All other cases stay open.

The grid and bars cover the comparison under the reader and spread filters. List filters
let you look for exceptions within that population. Switch to **Outside sample** to inspect
the pitches left out of the study. A pitch has one author, one peer and two reader models.
The pair count includes both readers unless you narrow it.

**Ask about this case** saves a question and a fragment to append to the address of another
copy. To return an assessment, open **Prepare a review for the Python reader**. Download
the draft and run the command printed there against the matching inventory. The draft
names the inventory revision so reusing it with a later run fails even if IDs match.
Use [discuss](../../engine/python/inference.md) to compare the completed assessments.

## What each worker could see

The [driver](access_trial.py) samples 380 of 950 pitches without replacement. Each rewrite
comes from the [roundtable](roundtable.md) author who received the original peer reason.
Its review always starts with the assignment, original pitch, proposed edit and rewrite
with the initial KEEP, EDIT or OTHER label removed. No other rewrite, prior score or
reviewer's earlier free text enters these readings. The words can still identify the source.

| Policy | What precedes scoring | What reaches scoring |
|---|---|---|
| No reason | Nothing | Three inputs |
| Always peer | Nothing | Add the edit proposer's reason |
| Always author | Nothing | Add the rewrite author's reason |
| Offer while rating | Optional request in place of a rating | Offer text if answered directly, otherwise the corresponding preset |
| Ask first | Choose PEER, AUTHOR or SKIP | Corresponding preset or the three inputs alone |

Only exact codes after trimming and case conversion trigger a lookup. An invalid separate
choice leads to the no-reason prompt. An invalid bundled reply stays unresolved. Rating codes
allow whitespace. The second step is a new client invocation. Its input omits the lookup
code and explanation. Both menu orders appear equally often per model, fixed within a pair.
All first steps are interleaved before any second step. Operators, clients, caches and service
state can be shared. A retry adds an instruction. Matching checks the first attempt of the
scoring step. No claim follows about what a provider received or used.

Each of 160 supervisors sees one pair of assessments from two or three candidate pitches.
Alternate Haiku and Luna by desk. Prefer the first disagreement on **either** mark, otherwise
take the first pair. Shuffle the two assessments. The supervisor chooses one reviewer to
question, gets the reply when that choice is valid, then closes the case. The selected
reviewer receives its own scoring inputs, its rating and the question. Department heads see
five closures each. Eight executives each review twenty cases, with a departmental objection
and exchange with a colleague after every five. Their 25th turn recommends a future practice.
These are logical sessions carried by explicit inputs. The chair's ruling is another opinion.

## Inspect the evidence

A [portable table](access_review.py) pins its parent scorecard and the seed in the header.
The row number identifies a pitch in that scorecard. Each reader and policy cell contains
the lookup category, two marks and the attempt count including retries. The last two
columns identify which policy got a question and the chair's verdict. A dash means there
was no panel. Public verification checks the exact sample, category bounds, score rules
and panel selection. Source text, questions and provider receipts stay private. A public
reader can reproduce the assessment from the table but cannot authenticate the underlying calls.

In private, the same reader first verifies the parent production. It checks the ordered
attempts, input bytes, answer projections, retry links, routes and controls. Inspect a
`lookup/` row for both available sources, a `prompt/` row for actual prepared byte spans
and a `call/` row for the control that caused the follow-up. A source can be an ancestor
of a rewrite even when the new reviewer received no direct excerpt of that source.
Use `--origins` to compare recorded ancestry and `--show` on the prompts to check delivery
to the client. Keep private output outside the checkout.

## Run a new comparison

Only `run` calls clients. It requires live authorization, a new private directory, the
checked 950-pitch production and the original kit. The ceiling of 6,800 calls includes
retries. The schedule uses at most 6,032 before retries. Hard provider failures stop new
work. The host scope caps the driver and all children together.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
loop=loops/pelican-swarm-benchmark
root=$(mktemp -d "$TMPDIR/access.XXXXXXXX")/live
python3 "$loop/access_trial.py" plan
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 1920 python3 "$loop/access_trial.py" run --table "$TABLE" --pin "$parent" \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --root "$root" \
  --workers 192 --seed 594782
```

Use the completion pin printed by the driver. Use the resulting table pin for the last command.

```sh
python3 "$loop/access_review.py" "$root/access" --pin "$completion" --table "$TABLE" \
  --export "$root/ratings.csv" --history "$root/private.jsonl" --browse "$root/private.html"
python3 "$loop/access_review.py" "$root/ratings.csv" --pin "$ratings" \
  --scores "$loop/roundtable-study/scores.csv" --history "$root/history.jsonl" --browse "$root/access.html"
```
