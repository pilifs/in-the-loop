# What changed between editions?

Suppose edition one required *ding* and ruled out *ring*. Edition two could keep
that requirement or swap the words. A writer sees the original pitch and proposed
edit from the [roundtable](roundtable.md). Can they write a new read-aloud line?
Can a peer catch a missed rule? The literal check is small enough for a reviewer
to dispute and repeat. It makes no judgment about the story.

## Reopen the 2,000-agent comparison

Run these commands from the repository root with Python 3.11 or later. Use a new
output folder. The reader checks the pinned counts, parent scorecard, assignments,
panel sample and both reviewer returns before writing the offline page.

```sh
study=loops/pelican-swarm-benchmark/edition-study
python3 "$study/review.py" --out "$HOME/pelican-editions"
python3 "$study/challenge.py" --changed fresh --stable carry --stop draft
```

Open `edition.html` in that folder. Compare **Old only** and **Both cards** for
**Luna** on **Unchanged** rules. Switch between **First draft** and **After review**.
Click a cell to find cases that went in one direction. Select **Peer accepted a miss**
to inspect the literal counts after a peer accepted the draft. **Ask a reviewer**
can save a question with a link fragment for another copy of this page. The draft
export binds the broad comparison, model and rule filters, and cites the selected
case. Narrowing the list alone keeps the full comparison as the question.

**Replay a handoff policy** picks one of the five observed paths when the rule
changes, another when it stays the same and one of two stopping points.
The comparison filters above it leave this population intact. Try **Current only**
on changes, **Old only** on stable rules, then remove peer review. The selected
line IDs and attempt totals are available as JSON. The same options on
`challenge.py` accept `fresh`, `carry`, `plain`, `named` or `push` for each
handoff and `draft` or `reviewed` for the stop. Add `--json` for all 50 totals
and the current selection. This replay assumes the studio knows when the rule
changed and can recombine independent paths. A new prompt, writer or panel
requires new work.

Use `python3 "$study/routes.py"` with the matching `itl` on PATH to check how
a current card can reach the peer around the draft. It repeats a running comparison
after a late observation and shows a similar route in Commons Pool. The [study
record](../../llm-dlc/loops/getintheloop-discovery-north-star-results.md#is-a-peer-enough-when-a-rule-changes)
includes measurements, contrary examples and limitations.

## What reaches the peer?

The [schedule](edition_trial.py) assigns five different writers of each model
to each sampled pitch. They either carry the first rule, see the current one too,
start fresh with the current rule, or choose whether to open a second record.
The two optional records have the same contents. One has a generic label and
the other a descriptive one. All workers read only the inputs prepared for that
turn. A peer from the other model gets a first draft and the current rule.
On RETURN the writer gets the draft, feedback and current rule for one repair.
Each supervisor can question a writer or peer about a case. Department heads
challenge the closures and executives share proposals across desks.
See the [frozen comparison](edition-study/plan.md) and [second reader's test](edition-study/challenge.md).

The [reader](edition_review.py) replays the schedule over the private source runs.
It checks the assignment, card in the task, exact input projections, first
prompts for both optional paths against their fixed counterparts, attempt order
within a turn, output projections, returns and desk choices. The client input
is the last observed boundary. A local check counts case-folded runs of Unicode
word characters in the line alone. A required count above zero and a forbidden
count of zero pass. Each phase can have up to three attempts. We count retries
without passing their private replies to the next call.

## What can another reader check?

Each row of the shareable CSV names a one-based pitch number in the parent
scorecard. The first heading binds the parent bytes and random seed. Each cell
holds the lookup, first required and forbidden counts, peer choice, final counts,
one attempt digit per stage and any supervisor route and mark. The last two
fields are dashes outside the supervisor sample. A skipped lookup still took
a call. A missing or unrecognized code cannot silently open a card or trigger a repair.

The reader checks the parent, sample, routing codes, count constraints and every
panel selection. The counts and choices are observations in this projection.
The client files are needed to check the original words and prompts. Open
`sample/pitch-NNN` for inclusion in the sample and `current/pitch-NNN` for
a rule. Inspect `edition/pitch-NNN-Luna-push` for a measured outcome.
Prefix that ID with `draft/`, `check/` or, where applicable, `repair/` for
the individual records. Each word check has a separate dependency on the rule.
A path to the check alone tells you little about the writer's instructions.

## Run another authorized trial

Only the run action invokes models. It needs the pinned private roundtable, the kit
and a fresh folder outside the checkout. The driver stops scheduling on a hard
provider error. Up to 6,816 calls precede retries, with 7,600 credits in total.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
loop=loops/pelican-swarm-benchmark
root=$(mktemp -d "$TMPDIR/edition.XXXXXXXX")/live
python3 "$loop/edition_trial.py" plan
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=1800% -p CPUWeight=40 -- \
  timeout 1920 python3 "$loop/edition_trial.py" run --table "$TABLE" --pin "$parent" \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --root "$root" \
  --workers 192 --seed 912631
```

Use the completion pin printed by the driver. The first page contains private
text. Use the printed counts digest in the second command.

```sh
python3 "$loop/edition_review.py" "$root/edition" --pin "$completion" --table "$TABLE" \
  --export "$root/lines.csv" --history "$root/private.jsonl" --browse "$root/private.html"
python3 "$loop/edition_review.py" "$root/lines.csv" --pin "$counts" \
  --scores "$loop/roundtable-study/scores.csv" --history "$root/history.jsonl" --browse "$root/edition.html"
```
