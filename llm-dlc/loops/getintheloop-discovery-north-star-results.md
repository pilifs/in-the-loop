# How agents find their way · 18 December 2026

[Commission](../../briefs/accepted/getintheloop-discovery-north-star.md) ·
[Portable investigation](../../loops/discovery/README.md) · [Python reader](../../engine/python/inference.md)

## Where the work stands

**The offline investigation works.** The local wrapper, Python ledger and native refresh index connect
an ordinary invocation to a review. Two agents could disagree about a real factory change while reproducing
the same selected evidence. A second application tested the same reader on an editorial decision and
four monitored simulations. No publication policy, proof verdict, provider configuration or dispatch rule changed.

The 64 GiB target was an aggregate of four independent 16 GiB ceilings. Three jobs overlapped and the
fourth waited for shared capacity. No single process had a 64 GiB ceiling and the machine did not use
64 GiB for this experiment. The configured maximum per job was 24 GiB and the domain session had 20 GiB.
A dedicated 64 GiB allocation would be needed to measure that single-run condition.
No live provider budget was specified for this comparison. The results establish local reproducibility
and costs. The behavior of fresh model sessions and human reader preferences remain open.

## Open it

From the root with Python 3.11+ and a new output filename, run

```sh
python3 loops/discovery/review.py --rebuild --browse "$HOME/decisions.html"
```

Open the printed file. Choose a reviewer, inspect the exclusions, open a citation and follow its earlier
and later links. The page contains selected public evidence and simulated records. A text filter narrows
the current group. A new Python query can replace the selection. The standalone distribution needs
only the [example folder](../../loops/discovery/) and `itl python --inference .` to verify the packets.
Omit `--rebuild` there. The extra step in a checkout checks source files, simulation and collector digests.

For your own work, wrap two commands with [`itl run`](../../engine/cli/README.md#why-did-todays-run-differ),
then type `itl inference`. A wrapper can know selected file hashes, versions and exit status while the
provider request remains unknown. The ledger distinguishes a prepared input, a captured item, an opaque
reference and upstream material. A return pins a reviewed inventory, question, selection, cited paths,
explanation and challenge. Recording that advice as input to a later attempt is a separate operation.
A request item can be recorded without any evidence of influence.

As a wrapper control, two foreground runs of the ten-seat rehearsal used identical code, 24 rounds and
different seeds (17 and 29). The offline snapshot showed unchanged instruction bytes and exit status,
different output hashes and no model or direct request evidence. The seed is in the studio ledger.
The wrapper alone could not identify it.

## Commons Pool #452 · what changed the decision?

[Extraction](../../loops/java-formal-verification/pool_discovery.py) checks the T1.12 parent side.
Its two primary searches each stopped at 450 runs with further work outstanding. Both jobs returned the
same caller observation bytes and ran the same scenario. Both job statuses were passed.

| Evidence | First assessment | Later assessment |
|---|---|---|
| Job | [8 December](../../verification/results/2026/12/08/20261208-180758-pr-commons-pool-452-review-2d727fd8/result.json) | [15 December](../../verification/results/2026/12/15/20261215-045612-14b-transfer-10-sche-t1-commons-pool-1d4dd80f/result.json) |
| Parent search | Open. Only A appeared. | Refuted. The forbidden two-idle result appeared twice, first at run 7, which the explorer repeated. |
| Separate diagnostic | Positions 54, 339 and 516 produced the forbidden observation outside the primary search. | No corresponding diagnostic in this inventory. |
| Paired review field | Open | Open |
| Elapsed job seconds | 2,230 | 1,116 |

A search for outside observations found four records. The [independent return](../../loops/discovery/pool-return.json)
instead found one registered refutation, one different answer and sixteen diagnostics without a registered verdict.
The first selection missed position 26, an **allowed** B result absent from the earlier search and present in the later one.
This matters when deciding whether to prioritize finding schedules or explaining eligibility.
The explorer and controller both changed. Neither the counts nor the timings isolate a cause.

The earlier report's digest was in a prepared view. That [handoff](rounds/14-transfer-10-round-3-handoff/1/members/t1-commons-pool--schedule-cover-2.json)
was [abandoned](queue-journal/2026-12-15/20261215T044217.743304Z-5fb2e283590c.json).
Its case label survived in the later job. A join on the label alone would misattribute the work.
The [replacement start](queue-journal/2026-12-15/20261215T044425.113902Z-7288fb69f768.json) records a single parent,
126,959 prior context tokens and no compaction at handover. A later assessment cites the earlier review.
The exact model inputs, use of a particular tool, and any mistake by the reviewer remain unobserved.

**Proposed boundary.** Give reviewers a discovery report with original links beside the qualified result.
Keep the qualification checker and dispatch authority unchanged. An alternative is to prioritize the registered
explorer and keep the current presentation. To distinguish them, vary the presentation and search policy
independently. Freeze scenario, limits, tasks and the qualification rule. Check actual request delivery.
Measure witness discovery separately from blinded decisions about the parent and the pair.
Include the case where a diagnostic only saw an allowed outcome. Do not teach the intended answer.
Neither proposal has been adopted.

```sh
python3 loops/java-formal-verification/pool_discovery.py --binary itl --out "$HOME/pool-comparison"
```

Withholding the first registration made only the first review incomplete in the declared graph.
Restoring it recovered the original inventory. A later observation added the registered match without
altering the earlier three. Cold and incremental answers agreed. Six controlled contexts varied shared
material, a fresh start, a short memory, linked originals, domain vocabulary and opaque compaction.
Holding the short summary fixed cut that path. Refresh stopped at the two authored summaries and
the shared request. These are observations of supplied information and replay limits. A model's next move
was left unknown. No new proof was attempted. The earlier bounded search stopped because another order
remained after the 450-run allowance. The changed explorer had already supplied a later, independent receipt.

## Pelican · repeat a choice over long sessions

[Four collected jobs](../../verification/batches/pelican-dialogue-64.json) ran
[the studio simulation](../../loops/pelican-swarm-benchmark/dialogue.py) at
`3d16bab7e4e4f11a178884c471fc8a6cdfc7dc45`. All four passed with network isolation and zero provider
calls. Each seed had 1,000 seats, 512 turns per seat and 512,000 attempts. A draw governs partner selection,
message opening, adoption, revision and missing responses. An unresolved question or timeout can repeat.
The rehearsal uses the production roster and artwork vocabulary. It creates no new picture book.
The [private adapter](../../loops/pelican-swarm-benchmark/press_history.py) can read metadata from an existing
production without opening prompts and answers. No private book or provider transcript entered this packet.

| Seed and ballots | First result ms | Update p95 ms | Capture s | Two rules s | Full check s | Step s | Peak MiB | Bytes | Changed pages |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [17](../../verification/experiments/pelican-dialogue-64/17/results.json) | 9.66 | 3.53 | 7.57 | 1.35 | 8.65 | 19.95 | 982.90 | 216,070,651 | 10 |
| [29](../../verification/experiments/pelican-dialogue-64/29/results.json) | 8.83 | 3.63 | 7.70 | 1.38 | 8.92 | 20.36 | 984.70 | 215,999,351 | 9 |
| [41](../../verification/experiments/pelican-dialogue-64/41/results.json) | 9.89 | 3.51 | 7.68 | 1.32 | 8.86 | 20.16 | 984.39 | 216,041,277 | 10 |
| [53](../../verification/experiments/pelican-dialogue-64/53/results.json) | 8.65 | 3.34 | 7.27 | 1.17 | 8.13 | 18.84 | 983.14 | 216,046,691 | 8 |

First result includes producing and selecting one round. Update covers evaluating the new round only.
Capture includes incremental search. The full check regenerates all draws, handoffs, actions and replies,
compares the inventory digest and complete selection with an independent cold pass, then checks both ballots.
Step time includes reporting and excludes checkout preparation. Peak is the runner's cgroup measurement for
one step. The first three jobs ran from 04:03:42 to 04:04:26 UTC including preparation. The last ran from
04:07:03 to 04:07:39. The sum of per-job peaks would not measure simultaneous use.

The 2,048,000 attempts include 239,873 adoptions and 64,294 missing replies. The canonical inventories
would occupy 864,157,970 bytes. The portable review retains a 240-attempt example, measured totals,
every page tally, the first occurrence order for ties, and a winning example per ballot.
The full turn lists can be regenerated from pinned code and seeds. To inspect any one, use a new private output path.

```sh
python3 loops/pelican-swarm-benchmark/dialogue.py --size 1000 --rounds 512 --seed 29 --history "$HOME/seed29.jsonl"
python3 engine/python/itl_inference.py "$HOME/seed29.jsonl" \
  --pin 4942074352ba0ab9dfcdfac4275d88deba8eb00529ded570c0788265629d1a90 --show 384/121
```

The original ballot considered the last 256 rounds. The alternate used the last 128, required a supplied
peer draft and at least one agreeing input. Selected votes went from 721,361 to 77,769. Winners differed
on 37 of 48 pages. Seed 29 had three tied ballots. Its page two changed from kite to hat with ties on
both sides. An alphabetical tie break would give the wrong answer. The [second reader](../../loops/discovery/sample-return.json)
also found a hat sent to two recipients in the small sample. One adopted it, the other revised to fish.
Only 30 of 62 supplied drafts led to a recorded adoption. A handoff count alone hides the distinction.

## Can we isolate the three edits?

A separate local control at the same source used seed 17, 1,000 seats and 128 rounds.
It read back the saved 53,532,386 bytes at SHA-256
`8fa290bb2d346e5f7d92723d63d9187f619786c7def45b92d7718b3159bb04c0`.
Changing three penultimate attempts together stopped at four external decisions, seats 0, 1, 2 and 6
on turn 127. With a local debug binary, loading the native index and answering the first edit took 654 ms.
The next 1,000 triples of consecutive seats wrapping at 1,000 took 70 ms total, including Python IPC.
These sparse one-turn changes measure a different operation from a cold simulation.

Holding the replies fixed, requiring a peer alone changed eight winners. Changing all three settings also
changed eight, but the peer-only edit changed page three while the combined edit changed page four instead.
Reproduce the eight-way comparison from the repository root.

```sh
PYTHONPATH=loops/pelican-swarm-benchmark python3 - <<'PY'
from itertools import product
from dialogue import Ledger, Policy, editorial, season, production
h = Ledger()
for _ in season(h, production.roster("mixed", "swarm", 1000), 128, 17):
    pass
control = editorial(h, Policy(64, 0, False), 128)
for settings in product([64, 96], [0, 1], [False, True]):
    comparison = editorial(h, Policy(*settings), 128)
    print(settings, [a["page"] for a,b in zip(control["spreads"], comparison["spreads"])
                     if a["prop"] != b["prop"]])
PY
```

## Put the four histories in one native index

A local measurement on the optimized CLI at `f810074bdc0c` streamed all four seeds into the same
[append-only index](../../engine/src/inference.rs). The projection retained direct inclusions alone.
Its 2,048,004 observations include the four assignments. There were 4,523,090 edges. Generating the
routes, sending them over pipes and loading the graph took **4.64 s** including one check per seed.
The native child peaked at **48,812 KiB RSS**, excluding the Python generator. This measures topology
and refresh boundaries. It omits the payloads, query materialization and independent history checks
included in the monitored jobs.

After loading the last seed, the client revisited all four original cuts 250 times. Each request
changed the first three seats on turn 510. The first stops agreed with the observed direct links
on turn 511 (4, 3, 3 and 3 reached seats). These 1,000 calls took 38.2 ms including IPC.
The operation is sparse and the four inputs repeat. This timing cannot estimate a broad early edit
or the time needed to collect a fresh model response.

<details>
<summary>Reproduce the measurement on Linux with the optimized CLI</summary>

This is a compact benchmark of the native wire interface. Use the [Python client](../../engine/python/inference.md)
for general investigations. Run the following in Bash at the root.

```sh
cargo build --offline --locked --manifest-path engine/Cargo.toml -p itl --release -j 1
PYTHONPATH=loops/pelican-swarm-benchmark python3 - engine/target/release/itl <<'PYTHON'
"""Exercise the compact, streaming native index over all four rehearsal graphs at once."""
import json
import resource
import subprocess
import sys
import time
from dialogue import production, season

class Routes:
    def __init__(self, worker):
        self.worker = worker
        self.head = self.edges = 0
    def send(self, packet):
        self.worker.stdin.write(json.dumps(packet).encode() + b'\n')
        self.worker.stdin.flush()
        return json.loads(self.worker.stdout.readline())
    def add(self, key, kind, source, *, facts, links=(), **unused):
        parents = [self.prior[x] for rel,x,_ in links if rel == "included"]
        self.edges += len(parents)
        self.next[key] = self.head + len(self.rows)
        self.rows.append(["external",parents])
        if key == "studio":
            self.prior[key] = self.next[key]
        if facts.get("turn")==511:
            if set(parents) & self.edits:
                self.expected.add(self.next[key])
    def plan(self, head, edits):
        r = self.send({"plan":{"head":head,"edits":sorted(edits),"hold":[]}})
        assert r["refresh"] == [] and r["held"] == []
        assert all(reason=="external" for _,reason in r["stops"])
        return {x for x,_ in r["stops"]}
    def collect(self, seed):
        self.prior, self.next, self.rows = {},{},[]
        self.edits = {self.head + 1 + 510*1000 + i for i in range(3)}
        self.expected = set()
        for turn in season(self,production.roster("mixed","swarm",1000),512,seed):
            self.head += len(self.rows)
            assert self.send({"append":self.rows}) == {"head": self.head}
            self.next["studio"] = self.prior["studio"]
            self.prior, self.next, self.rows = self.next, {}, []
        assert self.plan(self.head, self.edits) == self.expected
        return self.head, self.edits, self.expected

start = time.perf_counter()
with subprocess.Popen([sys.argv[1],"inference","--stdio"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as w:
    h=Routes(w)
    cases=[h.collect(seed) for seed in [17,29,41,53]]
    loaded = time.perf_counter()
    for _ in range(250):
        for cut,edits,expected in cases:
            assert h.plan(cut, edits) == expected
    elapsed = time.perf_counter()
    w.stdin.close()
    assert w.wait()==0
print(h.head,h.edges,[len(x[2]) for x in cases],loaded-start,elapsed-loaded,resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
PYTHON
```

</details>

## Verification record

The native journal and lineage commit was `6380a3b83609`. The Python distribution was
`1d81c83c0c44`. The first independent review and adapter were verified at `6c21296e2767`.
The four collector receipts are at `26cf6d5be83921a0c16f0d821a52d4a47466a0b0`.
The [mapping](../../verification/experiments/pelican-dialogue-64/README.md) preserves their original output identities.

The combined reader, receipts and tie checks were verified at `f810074bdc0c`.
`python3 lib/tools/test_costs.py run --changed` passed all 43 selected groups, 1,104 tests,
with no skips (`819afd8e6d1a487eb76999dc4baa5787`). All 57 Python tests under `loops/` passed separately.
The cost inventory lint passed. The full default and proof tiers and the full `loops/check.sh` build
were not run. An isolated directory with the distributed reader and portable example verified all four
assessments and emitted a byte-identical page. Chromium exercised the reviewer switch, exclusions,
missing results, a peer handoff and the tied ballot, with a separate narrow-screen check.
The offline export's SHA-256 was `2cca60db02200fab748e84e50b4a9a6cc49f5fe85bbb46890fa67241f314ce87`.
