# When a reviewer asks for a replay, what else should it get?

[Plan frozen before the run](pool-status-plan.md) · [Checked source case](pool_discovery.py) ·
[Receipt table](pool-status.jsonl) · [Offline reader](pool_status.py)

Two objects ended idle where exactly one should have. In Commons Pool #452, that happened both
in diagnostic 54 and in the later primary search. Only a repeated violation in the registered
search could refute the claim. The [first trial](pool-trial.md) found a reviewer who requested
the replay count and recommended refutation in **both** cases.

## Start at one lookup

In the follow-up, Luna again chose the replay record for diagnostic 54 at `0-1-ask`.
Its two fresh readings of that record recommended refutation. A third reading with the same
replay count, the governing rule and the source of the observation recommended leaving the
claim open. All three readers were asked whether the observation itself violated the claim.
The adapter omitted the primary search result from all three requests.

Run from the repository root with Python 3.11+. The reader needs no client sign-in, network
or original answers. It checks the frozen plan, recomputes every prepared input and displays
all 36 lookup slots, including those missing a usable response. Each row shows the three
readings in comparison order. Execution order rotates within each row.
The [protocol](pool_trial.py) keeps the v1 client names and stopping rules with the schedule.
Only an explicit trial run loads the Pelican provider adapter. For a quick comparison on the
same public inventory, use [`itl ask java/review`](../../.itl/README.md).

```sh
java=loops/java-formal-verification
out=$(mktemp -d "$HOME/pool-status.XXXXXXXX")
history="$out/history.jsonl"
python3 "$java/pool_status.py" --history "$history"
reader=engine/python/itl_inference.py
head=ec5b62aeee299777da7488249c9c17e43c3fb11c646e1433ef6a585dfe2646ae
python3 "$reader" "$history" --pin "$head" --compare 0-1-selected 0-1-repeat
python3 "$reader" "$history" --pin "$head" --show status/diagnostic-54
python3 "$reader" "$history" --pin "$head" --pairs \
  '{"kind":"reading","by":["lookup"],"arm":"arm","left":"selected","right":"status","measure":"parent","where":{"item":"diagnostic-54","route":"replay"}}' --directions
```

Drop `--directions` to see the member IDs, exclusions and unknown routes. Change the measure
to `seen` to compare the highlighted observation instead. With a current `itl` on PATH, try
the following in the same shell.

```sh
python3 "$reader" "$history" --pin "$head" --origins 0-1-selected 0-1-status
python3 "$reader" "$history" --pin "$head" --origins 0-1-selected 0-1-repeat
```

The added representation is `status/diagnostic-54`. Both readings of the selected record
use the same sources. The registration is an ancestor of the original job regardless of
which fields the adapter exposed. Follow `packet` in [the protocol](pool_trial.py) for
the exact projection. The rule is a trial paraphrase. The route comes from the source record.
A source link cannot establish what the model attended to.

## Did each handoff actually change?

Inspect two requests that led to a different recommendation and one where
the recommendation held. Use the same shell as above.

```sh
python3 "$reader" "$history" --pin "$head" \
  --input-diff 0-1-selected 0-1-status \
  --input-diff 2-4-selected 2-4-repeat \
  --input-diff 1-3-selected 1-3-status
```

The first comparison locates `status/diagnostic-54` between two shared
links and one shared trailing link. This is dependency order. The
protocol appends the rule and source at the end of the requested
record. The second comparison finds identical links. Its prepared
input hashes also match, yet the recommendation changed.
The third comparison finds an insertion even though both recommendations
were open.

Repeat this question for all planned lookups, keeping the 14 that
never got to a decision visible.

```sh
PYTHONPATH=engine/python python3 - "$history" "$head" <<'PYTHON'
from itl_inference import Ledger
import sys

with open(sys.argv[1], "rb") as f:
    h = Ledger.read(f, expected=sys.argv[2])
lookups = [r["facts"]["lookup"] for r in h.rows() if r["kind"] == "lookup"]
with h.native() as index:
    for arm in ("repeat", "status"):
        pairs = []
        missing = []
        for lookup in lookups:
            base = lookup.removesuffix("ask")
            ids = [base+"selected", base+arm]
            if all(h["reading/"+k]["mode"] != "gap" for k in ids):
                pairs.append(ids)
            else:
                missing.append(lookup)
        report = index.input_diffs(pairs)
        print(arm, report["changes"], "missing", missing)
        for row in report["comparisons"]:
            a, b = (h[k]["facts"] for k in row["targets"])
            if a["parent"] != b["parent"]:
                print(a["lookup"], row["diff"]["change"], a["parent"], b["parent"],
                      "same prepared bytes by hash", a["prepared"] == b["prepared"])
PYTHON
```

In all 22 completed comparisons with the repeat, the links and
prepared input hashes matched. One recommendation changed. In the status
comparison, 14 already had the rule and source. All 14 recommendations
held. Eight acquired an extra input. Six of those recommendations
changed. The decision to ask for the plan already selected which of
these groups each reviewer joined.

## Which requests named the rule directly?

Open one contrast. Ask for every position where a plan or the
short status appeared in these decision records.

```sh
python3 "$reader" "$history" --pin "$head" \
  --occurrences '["plan-1","status/diagnostic-54"]' \
                '["0-0-selected","0-1-selected","0-1-repeat","0-1-status"]'
```

The first decision names the plan. Neither of the next two names
either input directly. The last lists the short status. All four
have a path to the plan through earlier observations. Inspect
`packet` in [the protocol](pool_trial.py) to see which fields the
client actually prepared.

Check all recorded decisions. Use attempt IDs for this question.
The derived reading rows describe what was learned later.

```sh
PYTHONPATH=engine/python python3 - "$history" "$head" <<'PYTHON'
from itl_inference import Ledger
import sys

with open(sys.argv[1], "rb") as f:
    h = Ledger.read(f, expected=sys.argv[2])
sources = ["plan-1","plan-2","status/diagnostic-54","status/diagnostic-26","status/primary-2"]
attempts = [r["id"] for r in h.rows() if r["kind"]=="attempt" and r["facts"].get("stage")=="decide"]
with h.native() as index:
    print(len(attempts), "attempts", index.occurrences(sources,attempts,counts=True)["counts"])
    gaps = index.occurrences(sources,[r["id"] for r in h.rows() if r["kind"]=="reading"])
    print(len(gaps["unknown"]), "decision slots without an answer")
PYTHON
```

Of 66 decision attempts, 42 have a direct link to a plan and eight
to the added status. The other 16 are the two controls for those eight.
The 42 missing slots belong to 14 other lookups. A missing decision
cannot tell us which information a reader would have used.

## What changed on 18 December 2026?

All **three** replay lookups on diagnostic 54 had the same pattern as `0-1-ask`.
Haiku produced the other two at `2-0-ask` and `5-0-ask`. The four readers who picked the plan
all recommended leaving the claim open across all three readings. Five of the twelve planned
lookups on this observation yielded no choice.

| Highlighted observation | Usable lookups | Change on identical repeat | Change with status | Missing lookups |
|---|---:|---|---|---:|
| Diagnostic 54, violation | 7 | None | 3 refuted → open | 5 |
| Diagnostic 26, allowed | 8 | None | 1 open → unknown, 1 open → established | 4 |
| Primary 2, violation | 7 | 1 refuted → open | 1 refuted → open | 5 |

The table compares parent recommendations against the selected arm. Look at
**`3-2-ask`** before making status automatic. This reader picked coverage. With status it
recommended establishing the claim, even though that search was incomplete. At **`2-4-ask`**
a real refutation became open. The identical repeat also did that. Conversely, at **`1-3-ask`**
both unchanged readings flagged an allowed observation as a violation. The status reading
corrected that field while all three recommended the same parent disposition.

The plain menu produced eleven plan selections. The domain menu produced three plan,
seven replay and one coverage selection. Seven lookups in each group had no choice.
Matching by model, excerpt and menu order yields ten complete pairs and eight unresolved.
Six pairs changed from plan to replay and one to coverage. In the three remaining pairs
both selected the plan.

**Keep the requested record available.** One option is to attach its source and a link
to the registered primary result. A competing option is to supply the primary result
itself. A link can go unopened, and the full result may distract from checking the
highlighted observation. A fresh comparison could measure what readers actually open and
whether they still mistake incomplete coverage for proof. These few correlated readings
cannot establish a general effect. Five missing lookups on diagnostic 54 alone could
reverse the observed difference in refutation counts.

## Which comparisons have all three readings?

The offline reader asks which planned groups have a parent recommendation
in every slot, even if the answer is “unknown”. With the case and menu order
fixed, 22 of 36 individual lookups have all three readings. Requiring both
menus for the same model leaves 10 of 18 pairs. Requiring both models on the
same menu leaves 4 of 18 pairs. Requiring both menus and both models leaves
only diagnostic 26 in plan, replay, coverage order, one of nine groups.
A rule requiring complete groups would lose the diagnostic 54 disagreement.

From the Java loop directory, inspect the lookup that blocked three readings.

```python
import pool_status as status
h = status.inventory(status.RECEIPTS.read_bytes(), status.PIN)
print(status.reading_groups(h, "lookup").case("0-5-ask"))
```

## The first blocker and what would justify another run

The full comparison failed its completeness check. Luna's `0-5-ask` reply could not be
parsed as JSON. `1-1-ask` did the same. All twelve Luna lookups in the last four waves
timed out at 45 seconds. These failures left 42 readings unattempted. No retries.
First demonstrate that the client can reliably return the bounded choice within the
window at the proposed load. Then freeze a new balanced comparison, keeping these gaps
in the current history. The cause of the timeouts remains unknown.

The 36 lookups and 66 decision calls took 277.05 seconds from first start to last return.
Haiku reported $0.02476319 over 72 calls and 26,609 output tokens. Luna reported 621 output
tokens and no prices. Both reported cached inputs. Public and private checks regenerated
the same 345 observations and 208,218 bytes from 40,710 receipt bytes. Local verification
averaged about 19 ms over 30 in-process checks of each kind.

## Design and limits

The adapter prepared each of the three excerpts for each client under both menus and three cyclic record orders.
For each valid lookup, three fresh invocations of the same model received the original
excerpt and menu, the selected letter and the selected record. No earlier reasoning, other
answers or later review decision crossed that boundary. The status condition supplies a missing
rule and source together. The plan record already had both. None of the three prompts differs
when that record was picked. The adapter freezes its code, client versions, plan digest and
schedule before dispatch. Low-effort clients ran with tools restricted and separate working
directories. Account state, provider caches and timing could still be shared.

The public table holds response hashes and bounded choices, usage and timing. Add
`--private DIR` to `pool_status.py` with the original trial directory to verify the original
input and reply bytes and choice extraction. Without it, the answer projection is an
observation from the adapter. No provider request was independently observed. Measurements
change no dispatch, eligibility or publication decision.

## Running another authorized trial

Only `run` spends quota. Use a new private directory and signed-in clients. The original cap
was six simultaneous calls, each up to 45 seconds, at most 144 calls, with no retries.
A hard provider stop prevents subsequent waves. An invalid lookup prevents its three readings.
A missing answer makes the live completeness check fail. Use the reader to check partial
coverage separately, giving it the receipts and their independently retained SHA-256 via
`--receipts FILE --pin SHA`.

```sh
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
umask 077
java=loops/java-formal-verification
python3 "$java/pool_trial.py" plan --status
systemd-run --user --scope -q -p MemoryMax=3G -p MemorySwapMax=0 -p CPUQuota=300% -- \
  timeout 900 python3 "$java/pool_trial.py" run "$TMPDIR/new-pool-status" --status
```
