# Does giving a reason change an edit?

An author says KEEP. The independent reader still sees the suggestion in the revised pitch.
Use the [offline desk](desk.py) to find those cases, check the wording yourself and ask a
colleague whether to change the handoff. This branch of the Pelican studio studies decisions
and ends with a recommendation and an objection. It does not publish another book.

## Try the scorecard without private material

Run this on a Linux checkout with Python 3.11 or later. Use the scorecard and its pin
from the [results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md).
Choose new output paths. No account, live model, Rust build or previous run is needed.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/scorecard.py" "$scores" --pin "$digest" \
  --history "$HOME/history.jsonl" --browse "$HOME/compare.html"
```

The resulting page has the same controls, pairs and counts. It shows which rewritten texts
were identical within a pitch, with all prompt and reply text withheld. The scorecard has
its own inventory pin. Its pitch numbers start at one in roster order. Each arm column
encodes the label (K, E, O), blind decision (Y, N), second decision (Y, N or - if no call),
blind position and text group, then a dot and the number of distinct shared phrases.
A question mark indicates an unresolved value. The last two flags compare the real and repeat
client input and output bytes. The table supports independent calculation. Checking the source
bytes behind a score requires the private files.

## Start with a saved review

Open the private `desk.html` in a browser. No account or network is needed.

1. Pick **Blind assessment**, then **Empty field**. The three bars compare each setting
   against the real reason. **Fresh repeat** provides a measure of ordinary variation.
2. Under **Change in this pair**, choose **Changed here, stable on repeat**.
   Read the original pitch, suggested edit and both replies. Try **Shared wording** on those pitches.
   The two measurements can disagree even when the author labels both replies EDIT.
3. Reset the filters. Choose **Supervisors split Y and N**. Use the blind order column to
   read the two assessments. The next supervisor saw the same six inputs without earlier notes.
   These second readings deliberately concentrate on contested cases.
4. Choose **Ask about this case**. A fragment restores the same inventory, case and filters
   on a colleague's copy. Save the question as text to include your words and the evidence IDs.
   Free text stays out of the fragment. Everything in the page, question and draft is private.
5. To compare the calculations, expand **Prepare a review for the Python reader**. Include the
   objection, your view and a proposed experiment. The downloaded draft uses the selected
   metric, pair, models and spread. The filters below the model and spread controls narrow
   the case list only. They do not change the three bar totals or the draft's calculation.

With the matching verified inventory, put the two drafts beside the
[distributed reader](../../engine/python/inference.md). Set `head` to the inventory SHA-256
from the bottom of the page. Keep each review pin independently.

```sh
first=$(python3 itl_inference.py history.jsonl --pin "$head" --review draft.json first.json)
second=$(python3 itl_inference.py history.jsonl --pin "$head" --review alternative.json second.json)
python3 itl_inference.py history.jsonl --pin "$head" --discuss first.json "$first" second.json "$second" > discussion.json
```

The discussion checks both searches, citations and recorded paths. A changed classification
compares membership by observation ID. Look at the paired answers to see the directions of
the changes. A matched pair with identical labels can have two different arguments.

## Reconstruct the review offline

Use the original private folder `ROOT` and the digest printed at completion. Choose new paths
outside the checkout. The verifier rejects missing or changed inputs. It cannot authenticate
a replacement run if the reviewer also accepts a replacement pin.

```sh
umask 077
loop=loops/pelican-swarm-benchmark
python3 "$loop/desk.py" "$ROOT/table" --pin "$lock" \
  --history "$ROOT/history.jsonl" --browse "$ROOT/desk.html" --scores "$ROOT/scores.csv"
```

The JSONL file omits prompts, answers and creative text. It retains IDs, hashes, timing, usage,
routes, observations and gaps. The page contains private text. The code reconstructs each prompt
from the assignment, task, selected answer fields and retry count. A request is observable up to
the client input. Provider internals, sampling controls and cross-call cache behavior remain open.

- Each `prompt/ID` lists the checked representations, order, byte offsets and digests.
  Each `call/ID` points at that prompt and any failed predecessor. A retry adds an instruction.
  The failed answer stays outside the next prompt. A completed turn has separate `field/ID/choice`
  and `field/ID/reason` rows. The press caps the forwarded reason at 700 characters.
- Each `reading/ID` joins one response to its pitch, review and blind scores. `case` identifies
  the author within this run. Use `arm` values `real`, `repeat`, `neutral` and `absent`.
  Compare `label`, `repeats`, `verdict` or `second`. Unrecognized labels, no eligible phrase,
  uncertain scores and missing second reads remain gaps. Each response refers to four inputs to
  the calculation even though the author never saw the later judgment.
- Each `route/N` records the scores checked before deciding whether to ask for a second look.
  A second reader depends on that choice without receiving the scores. The final pair of executive
  calls records a recommendation and challenge. Neither changes the rules for later productions.

## Run a new live comparison

Preview the mixed roster and limits offline with `python3 loops/pelican-swarm-benchmark/roundtable.py plan`.
Only `run` starts model clients. Use authorized accounts and the original practice kit.
The following command needs a new private root. It allows 7,414 calls including retries.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
ROOT=$(mktemp -d "$TMPDIR/table.XXXXXXXX")/live
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=1000% -p CPUWeight=40 -- \
  timeout 2490 python3 loops/pelican-swarm-benchmark/roundtable.py run \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" \
  --root "$ROOT" --size 1000 --workers 64 --seed 71431
```

The seed assigns both author models across all twelve spreads and shuffles the reviewers so every
worker reads one other pitch. All four author requests for each pitch enter one shuffled queue.
They share the same assignment, pitch, edit, task and JSON object shape. Real and repeat use the
same reason. Neutral uses a placeholder with the same UTF-8 byte length before JSON escaping.
Absent uses an empty string. Length matching leaves token count and the effect of the placeholder open.
No earlier workshop reply is supplied.

Each supervisor assesses 23 or 24 cases in sequence. The first six inputs are the pitch, edit
and four rewritten pitches in shuffled order. The studio strips recognized leading labels
and withholds treatments and reasons. A rewrite can still contain clues. The remaining inputs
are this supervisor's previous notes. Each CLI call starts fresh. A malformed four-position score
leaves all four positions unknown. The first nonunanimous or uncertain score per desk triggers
a second assessment in the same order, without calibration notes. Each supervisor writes a memo.
Eight department heads propose checks and two executives debate the recommendation.

A fresh trial yields new pins. Check the actual roster, returned model IDs where available,
known cost coverage, retries and omissions before drawing conclusions. Blind judgments are
model opinions. A statement about readers or the quality of a book needs separate evidence.
