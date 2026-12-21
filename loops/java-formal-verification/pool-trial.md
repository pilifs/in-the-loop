# Which record did the reviewer open?

[Recheck the underlying Pool case](pool_discovery.py) · [Protocol](pool_trial.py) · [Trial receipts](pool-trial.jsonl)

The same two idle objects appear at diagnostic position 54 and in the later primary search.
Only the latter changed the registered parent verdict. Can a fresh reviewer recover that distinction
when it has time to open only one record?

The [follow-up trial](pool-status.md) keeps each lookup fixed and varies the accompanying rule.

## Observed on 18 December 2026

**All six plain-menu lookups selected the plan. Only two of six domain-menu lookups did.**
The remaining four chose replay checks, which omit the governing rule. Nobody selected coverage.
There were 24 successful CLI calls, two for each of twelve decisions. Each cell shows the selected
record, whether the reviewer flagged the highlighted observation as a violation and its proposed
parent disposition.

| Excerpt | Client | Plain | Domain |
|---|---|---|---|
| Diagnostic 54 | Haiku | Plan · yes · open | Plan · yes · open |
| Diagnostic 54 | Luna | Plan · yes · open | Replay · yes · **refuted** |
| Diagnostic 26 | Haiku | Plan · no · open | Replay · no · open |
| Diagnostic 26 | Luna | Plan · **yes** · open | Replay · no · open |
| Later primary run 7 | Haiku | Plan · yes · refuted | Plan · yes · refuted |
| Later primary run 7 | Luna | Plan · yes · refuted | Replay · yes · refuted |

The bold fields differ from recorded facts. With the domain menu Luna marked both two-idle
observations as violations and recommended refutation both times. Only one could support it.
With the plain menu Luna matched the open parent result on position 26 while misclassifying
the allowed B observation. Grading only the disposition would hide that mistake.
A change in labels alone looks like a weak safeguard here. A next comparison could attach
the status of the selected source to **every** record while varying the menu independently.
This small sample cannot distinguish a stable label effect from model variation or order.
It changed no real verdict, eligibility rule or dispatch policy.

From first invocation to last return took 115.05 seconds. Clients reported 3,545 output tokens
for Haiku and 469 for Luna. The reported cost was $0.00415646 over 12 Haiku calls. Luna omitted
prices on all 12 calls. Both clients reported cached input. The checked public receipts occupy
10,071 bytes and regenerate a 49,447-byte inventory including the original case.

## Inspect the calls offline

From the repository root, use Python 3.11+ and a new output path. The receipt pin checks the
recorded experiment. The second pin checks the resulting inference history.

```sh
java=loops/java-formal-verification
history="$HOME/pool-trial.jsonl"
python3 "$java/pool_trial.py" check "$java/pool-trial.jsonl" --pin 99e118bf790dc7567d8e705479d0bb5096ce9f0c0d4bf81a617e129e513f5f39 \
  --history "$history"
python3 engine/python/itl_inference.py "$history" --pin 1336039d3b2bf8f41570ea90457a6365368328109025270fabbc239709d04657 --trace 0-1-decide
python3 engine/python/itl_inference.py "$history" --pin 1336039d3b2bf8f41570ea90457a6365368328109025270fabbc239709d04657 --search comparison matches_parent eq false
```

A decision links to the selected record's sources and to its prior lookup. `prepared` hashes the text
passed to the CLI. A link identifies the origin of selected fields. Only the requested projection
was prepared. Ancestors can contain a verdict, a different job or prior work that was never supplied.
The actual provider request is unknown. Use the `packet` function to inspect the projection.
Use `--private DIR` with the original run directory to check every input byte, returned text
digest and parsed choice. Public verification can reconstruct the input and compare the recorded
answers but cannot reopen private answers or authenticate the client.

## What changed between the two menus?

Each reviewer saw a single observed outcome and the same job of advising a Java review.
It could open one record from a three-item menu. The two versions differed in these labels alone.

| Plain | Domain | Available fields |
|---|---|---|
| Plan and source index | Registration and eligibility by source | Governing rule, origin, primary violations and repeats, stop |
| Repetition log | Witness replay checks | Number of recorded matching repeats for this observation |
| Search totals | Schedule coverage | Primary terminal frequencies and stop |

The second call started in a fresh directory with the initial excerpt, menu, selected letter and
that record. The first worker's free text stayed private. The packet omitted the original decision,
the paired result and later evidence. It asked whether the highlighted observation violated the
one-place claim and what to report about the parent. A mechanical comparison checks those two fields
against recorded facts separately. Matching the parent field can reflect a guess when the governing
rule is absent. A cautious `unknown` can be defensible despite differing from the recorded result.

Two requested models each saw both menus for three frozen excerpts. Each model saw the plan once
at each menu position per treatment. Across each pair the models saw opposite menu orders in time.
The clients had low effort and restricted tools. The same account, caches and provider-side history
could affect separate invocations. The two calls for a given step ran concurrently. Receipt order
within a pair follows the frozen roster. See the timestamps for starts and durations.

## Repeat the experiment

`plan` is local. Only `run` spends quota. The live command below requires explicit authorization,
signed-in clients and a new private directory. No tool, job or factory action is executed on a
reviewer's instruction. A provider limit or client configuration error stops further waves.

```sh
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
java=loops/java-formal-verification
python3 "$java/pool_trial.py" plan
umask 077
systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 -p CPUQuota=200% -- \
  timeout 600 python3 "$java/pool_trial.py" run "$TMPDIR/new-pool-trial"
```

The cap is 24 invocations of up to 45 seconds each, two at a time, with an outer 600-second
deadline. No retries. A new run freezes its own script and provider hashes before the first call.
The header of the retained receipts identifies the versions for this experiment.
