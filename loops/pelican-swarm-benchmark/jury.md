# Would another reader see the same edit?

An author can accept a suggestion yet drop a condition. Two readers can disagree even about
the same sentence. Open the [live study results](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md)
for the saved votes, pins and an offline command. Start with **Read again** to see how often the
judgment itself changes. Switch to **Remove reason** to see which pitches move the other way.

## Read a comparison

Each row in the list is one pitch under one requested reader model. Choose a model or include both.
The four comparisons share one baseline, the rewrite made with a peer's actual reason.

| Comparison | What changes |
|---|---|
| Read again | A different worker of the same model reads exactly the same masked text. |
| Rewrite again | A new author response to the same prepared request gets a fresh reading. |
| Use filler | The peer reason was replaced with a placeholder of the same UTF-8 length before JSON escaping. |
| Remove reason | The same field was left empty. |

Choose a cell to inspect its cases. **Challenge either side** can find opposed judgments, an
accepted action with a missing qualification, or a pitch that never reached a panel. Select
**Ask about this case** to save a question or a draft for another reviewer. A fragment reopens
the same pair and filters on their copy. The two copies must have the same inventory pin.
The public scorecard withholds text. Keep private pages, drafts and their histories private.

The roster follows all 950 pitches of the [earlier workshop](roundtable.md). Each worker sees
the assignment, original pitch, proposed edit and one rewrite. Recognized leading author
labels are stripped. The peer's reason, author explanations, earlier supervisor scores, other
rewrites and prior notes are withheld. The text can still give clues. A fresh process runs
each call with restricted tools. Shared provider state, service-side prompts, caching and
sampling remain unknown. The second read checks the first attempt's prepared input.
Any client retry appends a corrective instruction.

The worker answers two questions in order. Did the requested action occur? Did its explicit
conditions survive? Y and N mean yes and no. X on the second question means the reader saw no
condition. A question mark leaves that question open. An unrecognized answer makes both unknown.
The combined verdict is N if either answer is N, Y for YY or YX, otherwise unknown. Change
the metric to see what that rule hides. A yes gives no evidence about writing quality.

### Which pitch can you cite?

You want to write **“Both models said the condition was kept.”** Haiku and Luna each gave
pitches 11 and 508 an overall yes twice. Which pitch can you cite on the baseline (`real`)? On
**Read again** (`duplicate`)? Can you cite the same pitch on both?

For each pitch, both readings used the same masked rewrite. Calls were shuffled.
`repeat` used another rewrite. In [jury-study/votes.csv](jury-study/votes.csv), the first
letter scores the action and the second scores the condition. YY means the model saw
the action and marked the condition kept. YX means it saw the action but no explicit condition.

| Pitch and CSV line | Baseline (`Haiku.real` / `Luna.real`) | Read again (`Haiku.duplicate` / `Luna.duplicate`) |
|---|---|---|
| [11, line 12](jury-study/votes.csv#L12) | YX / YX | YY / YY |
| [508, line 509](jury-study/votes.csv#L509) | YY / YY | YX / YX |

<details>
<summary>Check your citation</summary>

**Cite 508 on the baseline and 11 on the duplicate. Neither qualifies on both.**
Look for YY / YY. YX also earns an overall yes. Each reading gives you one citation,
but the pitch changes. These are model reports. X cannot establish that the text lacked
a condition. The duplicate is another judgment and cannot correct the baseline.

We chose these pitches for their opposite switches. Across the full roster, count each
pitch once. Leave out earlier Roundtable scores and panel decisions.
Of 950 pitches, 579 got an overall yes from both models on both readings.

| What changed within those 579? | Pitches |
|---|---:|
| Only the duplicate supports the sentence | 45 |
| Only the baseline supports the sentence | 56 |
| Marks change but neither reading supports the sentence | 38 |

Run the [offline check](test_jury_pitches.py) from the repository root. It verifies the
Jury file and its link to the [parent scorecard](roundtable-study/scores.csv), then checks
the marks, citations and counts above. It cannot tell how another reader would use them.

```sh
python3 factory test run loops/pelican-swarm-benchmark/test_jury_pitches.py
```

</details>

#### Does “every time” still hold?

“Both models gave this rewrite an overall yes every time.” That sentence
holds for four Jury readings on each of the 579 pitches. Pick one and
widen the claim to include the [Access study](access.md). Its ten reader
ratings cover the original rewrite under five policies. An overall yes
includes YX. The question of an explicit condition above still needs YY.

From the repository root, [build the comparison](jury_access.py) offline.
Open the printed file address in a browser with JavaScript enabled.
The command makes a new local file and needs only the three public score tables.

```sh
place=${TMPDIR:-"$HOME/.cache/in-the-loop"}
mkdir -p "$place"
folder=$(mktemp -d "$place/pelican.XXXXXXXX") &&
python3 loops/pelican-swarm-benchmark/jury_access.py --browse "$folder/pitches.html"
```

Choose a count to list every pitch in that group, or look up a number
across groups. Select a mark to see its column and the exact CSV line.
**Jury alone** returns to the four readings on the same pitch.
A pitch outside the checked sample has no Access comparison. If any
source check fails, the command withholds the comparison. You can still
use the Jury exercise above.

#### Which readings count?

Suppose the editor explicitly leaves out **Offer while rating** for both
models. A no on that policy can disappear from the count while another
rating still leaves the sentence open.

Choose **Exclude “Offer while rating”** on the same page. The four Jury
readings and eight other Access ratings count. Both `bundled` cells stay
visible with dashed borders. **Ask first** (`separate`) still counts.
Under **Compare full and restricted results**, try **Only no from
Luna.bundled**. Which pitch still has a gap? Choose **A no → Gap without
a no** to check. Inspect the excluded no and the remaining mark, then
choose **Jury + Access** to restore the original scope on that pitch.

This retrospective qualification changes the sentence an editor can
defend. It cannot tell us why the ratings differed, whether a model
changed its mind or how a future trial would turn out.

#### Reopen the exact mark

On pitch 61, exclude both **Offer while rating** judgments. Select Luna’s
excluded no in the `bundled` row. Under **Source cell**, open **Cite this
mark**, choose **Select text to copy**, then copy with your keyboard.
Keep all three lines together. Here is the example from this edition.

```text
Pitch 61 had a no across Jury and Access. Excluding both “Offer while rating” judgments leaves 11 yeses and 1 unresolved reading.
Access line 25 · Luna.bundled · direct.YN.1 · no · excluded
#pelican=5c37e674e74fe4ba8d32482794b4aa51c479a5343b4f4e2223429869b0fbfb4e&pitch=61&scope=restricted&study=access&column=Luna.bundled
```

On a [fresh local comparison](#does-every-time-still-hold), open **Reopen
a citation** and paste just the line starting with `#`. Choose **Open
reference** or press Enter. You can also append that line to your own
file address. Check Access line 25. The selected `direct.YN.1` is excluded.
The remaining gap is Haiku’s `separate` rating, `skip.??.2`.

Select that gap and choose **Keep in this tab** under **Cite this mark**.
Try **Jury alone** or **Jury + Access**. Under **Reopen a citation** you
can now open either kept mark with its original scope. Copy any citation
you want to keep before reloading or closing the page.

The page sends nothing. The reference names the checked edition, pitch,
scope, study and column. The recipient’s file supplies the counts and
source cell. A mismatch leaves the citation closed. Anyone can quote a
different sentence, so check the wording against the reopened evidence.

## Follow the panel

The seed shuffles the pitches into 400 groups of two or three. Each supervisor sees one case.
In shuffled pitch order, scan actual reason, repeated rewrite, filler, empty field and duplicate
reading. Prefer the first pair of fresh verdicts split Y and N, then a pair with an unknown,
then an agreement. Every fifth supervisor, starting with the first, prefers an agreement before
a split or uncertainty. The two readings within a selected pair are shuffled.

A supervisor may ask for evidence from the first reader, then from the second. The reader gets
their original three inputs, their own assessment and the question. The supervisor gets the
discussion. Each ASK can add one exchange. At the cap an unrecognized decision stays unresolved.
Groups of five final assessments and their underlying texts go to department heads. Each executive
receives twenty cases in four groups, seeing earlier notes with each case. After each group the
executive receives a department objection, weighs it and gets another executive's assessment for
the next turn. Turn 25 recommends a practice. Nothing here changes a book or a policy.

## Verify what happened

The public CSV names the SHA-256 of the original scorecard. Each pitch has ten two-character
ratings, then the selected arm, trigger, final panel verdict and exchange count. Four dashes
in separate columns mean no panel on this pitch. The public reader retains the entire earlier
inventory as a prefix. Original scores are comparison references. They never reached fresh readers.
Use `check_selection` in [jury_review.py](jury_review.py) with the contract seed to check
which rows should have been selected. The table alone cannot verify the underlying messages.

To check the private files, supply the original table directory and the new completion pin.
Use new output paths in a private folder.

```sh
umask 077
loop=loops/pelican-swarm-benchmark
python3 "$loop/jury_review.py" "$ROOT/jury" --table "$TABLE" --pin "$completion" \
  --history "$ROOT/history.jsonl" --votes "$ROOT/votes.csv" --browse "$ROOT/jury.html"
```

The verifier first checks the table against the parent pin in the jury contract. It repeats
the schedule from the seed and actual replies, checks the prepared bytes and ordered projections,
and verifies the decisions that led to questions and stops. It appends new observations to
the old private ledger. Use `--trace` on a vote to follow the masked rewrite back to the author.
`sample/N` records all candidate readings, including those that did not trigger a panel.
The sample controls the first chair call and does not appear in its prepared text.

## Run a new trial

Only `run` calls models. Preview the full configuration with `python3 "$loop/jury.py" plan`.
Use authorized accounts, a new private path and the checked 950-pitch table. The seed controls
assignment and order. A new trial yields new answers, timing and pins.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
ROOT=$(mktemp -d "$TMPDIR/jury.XXXXXXXX")/live
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 2790 python3 "$loop/jury.py" run --table "$TABLE" --pin "$parent" \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --root "$ROOT" \
  --workers 192 --seed 833721
```

The driver limits concurrent workers separately from the number of roles. Other roles use up
to 48 slots. There are at most 12,080 calls before retries. A 13,500-attempt ceiling includes
client retries. The deadline is 2,700 seconds after initialization. A hard provider or account
failure stops new calls.

While the workers are responding, follow the reported comparisons with the contract pin.
The command ends after the last first-stage read. Interrupt it to stop watching a stalled log.

```sh
python3 "$loop/jury_watch.py" "$ROOT/jury" --pin "$contract" --arm duplicate --follow
```

Omit `--follow` for one snapshot. The readout counts pairs that are missing both sides
separately from unresolved pairs. It covers complete event lines and reports a digest of that
prefix. A changed log needs a new reader. These provisional counts do not check prompt files,
authenticate a client or claim completion. Compare with the final verified history.
