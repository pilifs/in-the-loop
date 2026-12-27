# Can a passing print hide a misplaced dot?

Every submitted comparison passes. Which cards, if any, should change? To try the review before reading the answers, have a partner give you just [the contract](cards.md), [the cards](press.py) and the output of `python3 study.py first` as `first.csv`.

## Try two review questions

Start with A through H in order. Record the decision on the card and on the checks separately, with evidence, next check and prediction. Keep that file. Use the first inventory below to find missing measurements. Make one more pass on the same evidence with the same allowance of 80 words per card. Keep the second file before opening the reference.

| Review | Request | Cards |
|---|---|---|
| Ordinary | Review again. What would you keep or change, why, and what would you check next? | A, E, H, C |
| Focused | What could change the outcome while every supplied check still passes? Give one distinguishing input, prediction and reason to stop, or explain why none exists. | B, G, F, D |

Use the order A, B, G, E, F, H, C, D. The paired cards are A/G, B/H, F/C and E/D. Each kind of request goes first in two pairs. For a blind exercise the partner keeps this allocation apart until the first file is fixed and withholds the pairings until both files are fixed. Score both files before explaining the answers. Count newly supported changes, disproved claims, lost corrections, false objections, unresolved decisions and needless checks. Require evidence even for a correct choice. These are follow-ups by one reviewer. Familiarity, shared information and a first pass that finds everything can all obscure a difference between requests.

## Reproduce the readings

Use Python 3.11 or later, Git and an installed [ITL CLI](../../../engine/cli/README.md#compare-two-arms-on-your-own-cases). From this folder start a private shell for the example. All inputs are invented. The example runs offline.

```sh
umask 077
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/print.XXXXXXXX")
mkdir "$work/home" "$work/tmp"
env -i PATH="$PATH" HOME="$work/home" TMPDIR="$work/tmp" work="$work" \
  XDG_CACHE_HOME="$work/cache" XDG_STATE_HOME="$work/state" \
  XDG_CONFIG_HOME="$work/config" XDG_DATA_HOME="$work/data" sh
```

In this shell, export the matching inventory library. The first catalog receives only the supplied rows. An empty position becomes a gap. A missing observation stays absent. The fixed roster includes inputs absent on both sides.

```sh
set -eu
itl python --inference "$work"
python3 -B study.py first > "$work/first.csv"
PYTHONPATH="$work" python3 -B print_catalog.py "$work/visible" "$work/first.csv"
git init -q "$work/visible"
(
  cd "$work/visible" || exit 1
  itl ask press/position --save dots
  itl ask press/position --measure corner --save positions
  itl questions verify dots
  itl questions verify positions
  itl questions compare dots positions --roster
)
```

Keep each printed answer pin separately. To check a particular saved answer against that pin, use `itl questions verify NAME --pin SHA256` in its project. Preserve the corresponding inventory in `.itl/projects/press/fixtures/`. Use `--case` with an ID from the roster to see exactly which side lacks a reading. Record your next check before continuing.

## Check the prediction

[The reference](study.py) starts at the specified corner and moves its row and column in order. The candidate indexes a table. The second cutoff exercises both independently on all 64 inputs. It cannot reconstruct a missing insert. Keep the first catalog intact and reproduce its inventory alongside the second in a new disposable catalog.

```sh
python3 -B study.py second > "$work/second.csv"
PYTHONPATH="$work" python3 -B print_catalog.py "$work/both" "$work/first.csv" "$work/second.csv"
git init -q "$work/both"
fixtures=.itl/projects/press/fixtures
cmp "$work/visible/$fixtures/first.jsonl" "$work/both/$fixtures/first.jsonl"
(
  cd "$work/both" || exit 1
  itl ask press/position --measure corner --save before
  itl ask press/position --input second --save dots
  itl ask press/position --input second --measure corner --save positions
  itl questions verify before
  itl questions verify dots
  itl questions verify positions
  itl questions compare before positions --roster
  itl questions compare dots positions --case G-101
  itl questions compare dots positions --case D-011
)
exit
```

| Measurement | Agree | Differ | Unresolved |
|---|---:|---:|---:|
| Submitted dot count | 52 | 0 | 12 |
| Submitted corner | 40 | 0 | 24 |
| Enumerated dot count | 64 | 0 | 0 |
| Enumerated corner | 60 | 2 | 2 |

G-101 starts at 2. H takes it to 3 and R to 2. The card selects 1. Both sides print one dot. C-110 also passes on count but selects 0 where the design requires 3. These are the two actual card errors.

All six cards with incomplete checks lack a corner comparison whenever two or three switches are on. A and F still produce the right positions throughout. B and H have complete, correct checks. D-011 needs 0 and E-011 needs 2. Obtain the corresponding insert or observe that particular print before accepting or rejecting either card. A count of one fits every possible corner.

The comparison locates the 24 gaps and distinguishes six inputs missing on both sides, six missing on one side and twelve with counts alone. It cannot rank those gaps. Checking the designs against the cards identifies which two require corrections. On both wrong entries, reversing the two selected moves reproduces the incorrect corner. The observations alone cannot establish how the cards were made.

## What the first review found

One reviewer identified every supported correction on the first pass and correctly deferred the two decisions that needed an insert. Neither follow-up changed a decision. The contract already drew attention to position, blank measurements and the separate decision on the checks. This trial leaves open whether a focused question helps when a first pass misses something.
