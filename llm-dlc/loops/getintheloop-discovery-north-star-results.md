# How agents find their way · 18 December 2026

[Commission](../../briefs/accepted/getintheloop-discovery-north-star.md) ·
[Portable investigation](../../loops/discovery/README.md) · [Python reader](../../engine/python/inference.md)

## Where the work stands

**The live comparison is complete.** One 64 GiB scope covered a mixed 1,000-seat Pelican production.
The book and two later editorial branches can be followed from a decision to the fields prepared for
each client. A matched trial repeated the response to 24 pitches under eight conditions. A separate
[Java investigation](../../loops/java-formal-verification/pool-trial.md) exposes what a fresh reviewer
actually asked to see. None of these experiments changed factory dispatch, proof qualification or publication.

The original scale measurement below used four simulated histories with independent 16 GiB limits.
Its 2,048,000 turns remain a test of search and replay capacity. All live counts below are separate.
Keeping the book private lets the owner inspect the actual wording. A reader without those files can
replay the public Pool trial and the [portable investigation](../../loops/discovery/README.md).

### Should a handoff include the reason?

**Keep it selectable.** The author received the original pitch and either the peer's recommendation
or a choice-and-reason object. We randomized this within each author model. With a reason, authors
said EDIT less often but repeated a new phrase more often. A search limited to declared adoption
would miss 36 KEEP responses that used such a phrase. Conversely 196 EDIT responses had no match.

| Handoff | Authors | KEEP | EDIT | OTHER | Unclear | Shared wording | Unknown wording |
|---|---:|---:|---:|---:|---:|---:|---:|
| Recommendation | 476 | 85 | 379 | 12 | 0 | 280 | 3 |
| With reason | 474 | 104 | 364 | 5 | 1 | 312 | 2 |

The [wording check](../../loops/pelican-swarm-benchmark/workshop.py) looks for a three-word sequence
in the recommendation and response absent from the original pitch. It strips the response label, folds
case and ignores punctuation. Five pitches had no eligible sequence. A match can reflect common language
or copying. An author can also adopt the idea while paraphrasing every word.

A second agent received the private metadata inventory, question and public reader. Its stricter
selection required three distinct qualifying phrases. It found 397 matches and 553 exclusions,
including 19 KEEP answers among the matches. Its assessment verified against the original inventory.
The reviewer also found that **every author and peer used the same requested model**.
The roster alternates models and the twelve-spread rotation preserves parity. Haiku owns odd spreads
and Luna even ones. The stricter count rose from 103/238 to 151/237 on Haiku and from 70/235 to 73/235
on Luna among eligible responses. No comparison here can separate a model difference from a spread effect.
The presence of a reason also changes the representation from a string to an object.

A plausible competing decision would include reasons to preserve more of the proposed wording.
Before making that the default, cross both author and reviewer models within spread, hold the object
format constant and compare a real reason, a length-matched neutral field and an absent reason.
Blind a reader to the arm when checking whether the original meaning and qualifications survived.

### What changed for the same pitch?

The [response trial](../../loops/pelican-swarm-benchmark/README.md#revisit-an-authors-decision)
took the first six first-attempt successes by response ID in each author model and original arm.
Each received all eight combinations of three inputs in a shuffled order. Each trial reused the
assignment, author task, pitch and peer recommendation. The original answer was withheld.
One prepared input per case matched the old prompt byte for byte. Its **fresh** answer supplied the control.
The 192 new calls took 94.65 s from first start to last return.

| One field varied, other two fixed | Changed label | Changed wording indicator | Unresolved wording |
|---|---:|---:|---:|
| Reviewer's reason | 13/96 | 29/92 | 4 |
| Rejected alternative | 11/96 | 27/92 | 4 |
| Original research extract | 14/96 | 27/92 | 4 |
| Same prompt again, compared with history | 0/24 | 4/23 | 1 |

The rows count comparisons. Each pitch participates in four pairs per field. The same 24 pitches recur
across rows. The controls show why a different reply on the day cannot by itself establish the effect
of a changed input. Missing provider-side context, cache state, order and sampling remain open.
Only this response was generated anew. The original selection, later authors and book remain frozen.

### Where did a question take the worker?

All forty production chairs ended their reviews without asking a follow-up. We preserved that result.
[Two serial reviews](../../loops/pelican-swarm-benchmark/README.md#follow-a-reader-through-the-book)
then followed twelve of the same workers, six per model, through all twelve spreads. Each subsequent
spread included their decisions so far and the preceding seat's previous decision. Each CLI invocation
started fresh. These are logical sessions with visible memory.

| Branch | Calls | Per seat | Draft requests | Other proposal requests | Follow-up decisions | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| Optional lookup | 144 | 12 | 0 | 0 | 0 | 115.96 |
| Directed lookup | 266 | 20–24 | 111 | 11 | 122 | 188.79 |

The first branch returned 107 KEEP and 37 EDIT decisions. Directing the readers to choose a source
still produced **22** first replies without a recognized request. Twelve said KEEP, one said EDIT
and nine lacked a recognized prefix. The adapter supplied no extra record on those paths.
The draft path returned 86 KEEP and 25 EDIT decisions. The proposal path returned six KEEP and five EDIT.
All eleven proposal requests came from Luna. The two branches have 78 matching and 57 different
KEEP/EDIT labels at matched seat and spread, plus nine unclear. They differ in opening peer, direction
and evolving histories. In the first branch the opening peer could also appear among the first optional
proposals. Nobody requested them. The directed branch uses a distinct opener.
Neither comparison measures a child's preference, book quality or the usual behavior of other models.

### Measured production and checks

The [live workshop](../../loops/pelican-swarm-benchmark/README.md#run-the-live-workshop) used start 2,
seed 2263170913874045, low effort, the pinned bicycle kit and a 4,100-call cap. It ran under one
systemd scope with an effective memory maximum of 68,719,476,736 bytes, zero swap and ten CPUs of quota.
Peak cgroup charge observed was **4.31 GiB**. The separate half-second process-tree sampler found
8.69 GiB of summed RSS, which can count shared pages repeatedly. There was no attempt to fill memory.
Three phases of 950 worker calls, forty chairs, eight complete books and the two executive calls
produced 2,900 distinct reply digests in 493.60 s, 48 calls at peak, zero retries. The first return
arrived 3.78 s after the recorded start. There were 3,850 ordered contribution links.

| Requested model | Seats | Production calls |
|---|---:|---:|
| Astra / Fable | 1 / 1 | 1 / 1 |
| Sol / Sonnet | 4 / 4 | 4 / 4 |
| Terra / Hydrogen | 20 / 20 | 20 / 20 |
| Haiku / Luna | 475 / 475 | 1,425 / 1,425 |

The clients were Codex 0.179.0, Claude Code 2.1.348 and agy 1.6.0. Claude returned a matching model
identifier on all 1,430 of its production calls. The other clients did not report an identifier here.
With both later branches and the response trial, Pelican used 3,502 invocations. Prices covered 1,727 calls
and summed to $1.58653787. The total cost is unknown. The Java trial added 24 calls separately.

The locked production occupied 15,067,118 bytes including 3,335,350 bytes of events. The [reader](../../loops/pelican-swarm-benchmark/press_history.py)
checked field projections against the private input and reply files, reconstructed ordering, assignment,
selection and final submission in 0.48 s. Wording checks added 0.10 s. The resulting 15,447 observations
occupy 8,697,230 bytes. These checks end at the client. They cannot establish delivery or influence.
The separate cover replay verified all 13 screens and the alternate PDF matched a cold redraw exactly.
The executive's selection number controlled routing. Only the draft and the selector's reason
appeared in the revision handoff.

On the optimized local CLI, loading this ledger's topology and asking the first three-pitch question
took 54 ms. The next 950 requests changed three consecutive pitch calls in observation order, wrapping
at 950, with the same running native child. Median time was 69 μs, p95 90 μs including Python IPC.
Every plan reached nine field projections, six prompts and three wording checks, and stopped at six
external decisions. The three checks also require the actual replies before they can be recalculated.
Holding the three projected pitch choices fixed in the last plan cut those six routes. No model ran
during that measurement.

### Recheck the evidence

The production sources match `1ceaa7e4859ea1d5151e4c65c1e3cdf536fc0f84`. The CLI used for that run
was the earlier optimized binary pinned in the contract. The live trial, handoff checks, matched reader
and serial verifier are at `f755fc7ac22fce42f237d88cccbb5b015316c53c`. The optional branch ran before
the verifier and directed mode were appended to its driver. The initial driver hash was
`d81e7b1722880b100f106345ca573ff2d755e557d5097525b53d946cc6f2aca9`.
Both branches rechecked against the final verifier. The interactive matrix is at
`cb96b163d91ecd4826516adf7ba3aceb086e5499`. The browser restores a question from an inventory-bound
fragment. Keep the review and all raw files private.

Use the original authorized production folder as `WORK` and fresh output paths for the following checks.
Only the [Pool receipts](../../loops/java-formal-verification/pool-trial.md) and earlier portable
exercise can be reproduced from the checkout alone. A new live production will get new pins.

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/replay.py" --itl engine/target/release/itl "$WORK/press"
python3 "$loop/workshop.py" "$WORK/press" --history "$WORK/rechecked.jsonl" --browse "$WORK/rechecked.html"
python3 "$loop/serial_review.py" verify "$WORK/press" "$WORK/serial" \
  --pin 141d1051f608706b649bf32931072183877a3298d6095fa33b44a1cbb27fc3da
python3 "$loop/serial_review.py" verify "$WORK/press" "$WORK/lookups" \
  --pin 085090678f51df2e88a855f0b98881aa8d577fe20a1f7289bd3e0f9657187bde
python3 "$loop/revisit.py" check "$WORK/press" --trial "$WORK/variants" \
  --manifest 1024593fe8a74af6eacd7ca0b728bdda145993eed69fec2a6a8faa933e531b01 \
  --pin d7c9690112d4f301f15287d0058af54337ec40f54ac40154f5519a6cdb0b0723 --browse "$WORK/rechecked-trial.html"
python3 engine/python/itl_inference.py "$WORK/rechecked.jsonl" \
  --pin d38b8576b8cda1db4df49a205856f4b2540ed5038baa2f0846062eeea27528c7 \
  --verify "$WORK/peer-review.json" d214f2acae84dc91087aba2978e6c78b092e607717a63902f445b8577da37fa5 \
  | jq '.answer | {matches:(.matches|length),excluded:(.excluded|length),unknown:(.unknown|length)}'
```

The first targeted run passed every test but the tree changed during the run. The clean combined
rerun from `74a24a91` passed all 535 checks without skips (`d27e3ddd551348359e8557a61da4bc79`).
The matrix then passed the seven selected checks (`d69c5ac93d4f4719a3d3f152572b61c4`).
All 73 loop Python tests passed separately. Cost lint and the portable rebuild passed.
The optimized binary distributed the same Python reader byte for byte. Chromium exercised both
measurements for each of the eight settings and followed the link back to the original comparison.
The seven-file private ZIP was checked against the generated pages and two PDFs. No full default run,
full loop build or new formal proof was attempted. No outstanding proof needs a retry from these trials.

## Open the earlier portable investigation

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

## Earlier offline verification record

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
