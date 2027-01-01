# Did the crew agree to stop?

Ten writing rooms started with a hundred whole books each. Open the
debates on one book using Python 3.11 or later. The public tables and
reader work offline.

```sh
study=loops/pelican-swarm-benchmark/forum-study
python3 "$study/review.py" --story 431 --reactions --out "$HOME/pelican-forum"
```

Open **forum.html** in the new folder. Choose a story count to inspect
the cases behind it. Expand round three under either rewrite. Click a
worker reply to see the prepared inputs, the exact vote or an unclear
result, and the two later attempts at the same task. **Ask a reviewer**
saves a question and a link to that turn with the filters and both
inventory pins. Review your own free text before sharing. The public
page omits the writing. Keep private pages and original calls private.

On **0431**, critic and defender repeatedly chose the same spread to
change and to keep. Hold's fourth draft put “whoosh” inside the book
as well as at both ends. Its fifth changed only spread nine and still
missed the check. The anonymous reader picked the second position four
times. Switching the order switched the winning manuscript. The
three-way ballot sent Hold to the supervisor, who said NO.

Try **0190** next. Open won every two-way vote. Given a third choice
the worker selected the unchanged manuscript. That version received a
YES and eventually the executive's recommendation. On **0519** one
crew asked for more even at the fifth-round limit. A count of five
rewrites alone cannot establish agreement.

## What the workers knew

Take the 100 manuscripts edited with one review in the interrupted
[appeal](appeal.md). Retain the worker discussion through its first
complete edit. The four reviews concern the **preceding** manuscript.
The new crew sees one on Hold. On Open it sees all four in their
originally shuffled order. The earlier crew still saw just one. No
partial rereading, prior senior decision or later evaluation enters
the new debate.

The [plan](forum-study/plan.md) uses the same Luna seats on both
branches. Each exchange adds an objection, defense, cross-examination,
mediator's recommendation and whole-book revision to the ledger.
Critic and defender respond separately. Either exact MORE after rounds
three and four opens another round. An unclear choice cannot request
another round. The cap is five. A check counts nonempty spreads, the
required word in the opening and ending and forbidden uses elsewhere.
The movement check compares word tokens at each position. Case or
punctuation alone need not change it. Neither test measures quality.

A fresh worker reads two anonymous versions twice in each order. The
first order is randomized. The four slot names identify inputs,
independent of completion order. An identical initial input can be
followed by a correction on retry. Compare **Always Open** with
**Always first place**. In the latter, the same position won all four
times and the winning text changed. A separate three-way selection
includes the unchanged start. Its choice advances. An unclear
positional vote routes to the first option and stays unclear in the
analysis. The supervisor questions a worker about that version before
ruling. Heads challenge each other. Executive advice carries no
publication authority.

## Try a different decision

```sh
python3 "$study/review.py" --cap 4 --extend clear --rule unanimous --out "$HOME/pelican-variant"
python3 "$study/challenge.py"
```

The viewer always shows the recorded schedule. **policies.json** holds
45 summaries, the selected scenario by story and the first missing
responses. The three variables are independent.

| Option | Choices |
|---|---|
| `--cap` | End after at most 3, 4 or 5 debates. |
| `--extend` | Reopen on either MORE, on both, or until both answers are clearly DONE (`either`, `both`, `clear`). |
| `--rule` | Keep `shortlist`, use the first vote in either order (`first`, `reverse`), or require three or four votes for a rewrite (`majority`, `unanimous`). Fall back to the original selection without the required votes. |

A longer dispute needs a new objection. An earlier stop can leave two
recorded texts that never appeared together. That requires five fresh
ballots. A different choice needs a new supervisor hearing even if
the texts happened to match. All five ballots stay on file. Only the
selection controls the original hearing. The proposed policy is never
sent to that supervisor.

### Repeat one decision

The [second experiment](forum-study/focus.md) takes every third-round
critic and defender response, whether clear or unclear. It compares
an exact repeat with a short handoff. The latter retains the previous
manuscript, four arguments and revision plus the literal check. Inspect
the paired differences, including cases going the other way. Neither
set of answers changed any worker's history.

On **0431**, Hold's critic originally asked for MORE. The exact repeat
said DONE. With the short handoff both speakers said DONE on Hold and
MORE on Open. Across all 400 decisions there were 56 clear full repeats
and 236 clear short replies. The short handoff gained a clear answer
198 times and lost one 18 times. Of 38 decisions with two clear answers,
16 switched. On **0519**, Hold's original critic and the later full
repeat by the defender each returned a copy of the draft in the vote
field. Both short calls said DONE.

In the study directory use the common Python reader shipped with the checkout.

```python
from review import load, QUESTION, reactions
import focus_review
h, data = load()
votes = h.watch_patterns(**QUESTION, where={"split": True})
print(votes.agreements())
print(votes.case({"story": "story-0431"}))
before = h.revision
start = reactions(h, data)
print(before, h.revision, start)
print(h.watch_patterns(**focus_review.QUESTION).agreements())
print(h.compare("prompt/repeatholdrebut3-430", "prompt/recentholdrebut3-430"))
```

**history.jsonl** includes both studies. Its digest is the replay
inventory shown under **Inventory and seed**. To check a saved reaction
from the repository root run

```sh
python3 engine/python/itl_inference.py "$HOME/pelican-forum/history.jsonl" \
  --pin a22125d25a305e20a53e0971cc1c5cb0bd73277eedcd9f77651917c1e6e4862c \
  --show reaction/recentholdrebut3-430
```

**discussion.json** compares
two assessments pinned to the forum before the later replay. To run
another comparison, copy the two JSON drafts, keep their inventory pin
and supply `--drafts LEFT RIGHT`. Change the citations and add or
remove filters. The scripts check the named observations. Authorship
is self-declared. The [independent selection](forum-study/selection.md)
also tests the idea in Commons Pool.

```sh
python3 "$study/check.py" --binary core/engine/target/release/itl --scale
```

Omit both options for a small check of late arrival and exact
reconstruction. The binary adds native route and ballot alignment
checks. Scale replicates the 400 observed ballots into 25 independent
shards of complete cases for a million measurements. It adds no model
evidence. The public reader trusts the private observer for lengths,
identities, checks and the displayed judgments. Actual provider
delivery, shared state, sampling and influence remain unknown.

## Private recordings

The following commands use existing private evidence outside the
checkout. `$appeal` names the unfinished recording. Each earlier
variable names its private stage directory. Each pin is the SHA-256 of
a completion lock except for the [appeal interruption](appeal.md#private-verification).
Use new output directories. No calls are made by either verification.

```sh
loop=loops/pelican-swarm-benchmark
earlier=(--hearing "$hearing" --board "$board" --clinic "$clinic" --council "$council" --original "$rooms")
python3 "$loop/forum_review.py" "$forum" --pin c0b766f94926c632087e78b8984a1da8a5178410305bc1575501c8474a919f82 --parent "$appeal" \
  "${earlier[@]}" --private --out "$work/checked"
python3 "$loop/focus.py" verify --root "$comparison" --pin 2cf9c4e152968f20b7ceed9fad47c2e292533b5a2d8001326c372861da96300d --forum "$forum" \
  --appeal "$appeal" "${earlier[@]}" --out "$work/rechecked"
```

The forum checker reopens seven recordings. It checks every contribution
and its position in the prepared client bytes, including reasons, bare
choices, the literal report and corrections after a failed call. It
verifies which pairs of anonymous inputs were identical. For an interrupted
forum, `--interrupted` takes the hash of the canonical
`forum_check.snapshot(directory)`. Only completed barriers can send
replies forward. A snapshot does not serve as a completion lock.

The two **run** actions below spend model capacity. Use fresh roots and
record new pins. Only a completed forum can feed the comparison.
The private pilot kit is the same one used in the writing rooms.

```bash
scope=(systemd-run --user --scope -q -p MemoryMax=32G -p MemorySwapMax=0 -p CPUQuota=2000% -p CPUWeight=40 -- timeout 3720)
python3 "$loop/forum.py" plan
"${scope[@]}" python3 "$loop/forum.py" run --kit "$kit" --root "$new/live" --workers 200 \
  --parent "$appeal" --pin ec03696040642c74e12b3fa4a55b60612fe98854bb94b864e193a3b65740cc5f "${earlier[@]}"
forum="$new/live/forum"
pin=$(sha256sum "$forum/lock.json" | cut -d' ' -f1)
"${scope[@]}" python3 "$loop/focus.py" run --kit "$kit" --root "$new/compare" --workers 160 \
  --forum "$forum" --pin "$pin" --appeal "$appeal" "${earlier[@]}"
```

Each new recording has its own contract and ledger. Focus keeps the
original assignment card, including its displayed limits and start
number. It schedules 800 fresh contributions with at most three
attempts each. Calls use separate tool-restricted client invocations.
The forum uses the existing roster with Luna crews, Terra and Hydrogen
supervisors, Sol heads and an Astra executive. Earlier Haiku readings
remain on file. The unfinished mixed trial was left untouched.
