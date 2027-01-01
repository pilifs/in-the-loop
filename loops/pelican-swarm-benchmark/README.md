# Pelican Swarm Benchmark

Can a thousand agents make a better bedtime book than one?
The bicycle pilot asks for an original pelican picture book for ages 4–7.
Credit goes to [Simon Willison's bicycle prompt](https://simonwillison.net/2024/Oct/25/pelicans-on-a-bicycle/) and the [independent gallery](https://pelicanbenchmark.com/).

[Produce a book](#produce-a-book) · [Compare the runs](#compare-the-runs) · [Rehearse without a model](#try-the-runner-up-cover)

The commands below live in [projects/](../../projects/pelican-swarm-benchmark/README.md). Their old names here keep working.

[Open the live bicycle report and check its source](runs/README.md) ·
[Compare the scripted cover decisions](runs/README.md#compare-the-rehearsals) ·
[Follow a long studio conversation](#follow-a-long-studio-conversation) ·
[Explore workshop decisions](#explore-workshop-decisions)

## Explore workshop decisions

[What happened after both workers wanted to stop?](recess.md) · Reopen an early agreement, compare the vote with and without reasons, then follow the rewrite.

[Why did the winning manuscript change?](reserve.md) · Follow optional replacements and compare three worker debates on the same two starting books.

[Which drafts reached the debate?](rivals.md) · Compare eight whole books per crew and trace the ones workers never saw.

[Which promises survived a full rewrite? Compare votes and replay the bargain](pact.md) ·
[Which vote would you check? Compare a worker lookup with its repeat](inquest.md) ·
[How did a tie hide eight reversed votes? Open the worker debate](witness.md) ·
[Did the right total come from the right votes? Follow a peer challenge](recount.md) ·
[Did the question change the vote? Open the two drafts and challenge a reader](duet.md) ·
[What survives a handoff? Follow the disputed drafts and compare two routes to the author](crossing.md) ·
[Should a defender vote independently? Compare three replies, rewind the debate and follow a rejected draft](quorum.md) ·
[Who changed their vote? Compare the same memo with and without six reviews](caucus.md) ·
[Should the mediator see the reasons? Compare two votes and ask about a pair of turns](charter.md) ·
[Should a crew keep its draft? Follow the debate and challenge the vote](accord.md) ·
[Should the crew open the reviews? Follow three readers across a repeated manuscript](petition.md) ·
[Should writers see a reader’s verdict? Compare both debates](treaty.md) ·
[Would the same worker vote differently? Replay a whole-book debate](exchange.md) ·
[Follow a disputed edit, reopen its sources and compare clear votes](recall.md) ·
[Did the crew agree to stop? Compare paired rewrites and replay the vote](forum.md) ·
[Ask why the same reader changed its mind](appeal.md) ·
[Open the worker dispute and compare identical inputs](hearing.md) ·
[Follow an editorial dispute through a mediator and test 64 decisions](board.md) ·
[Give the writing crew a check and follow their response](clinic.md) ·
[Reopen a worker debate and reverse the ballot](council.md) ·
[Follow a story through six rounds of debate](rooms.md) ·
[Check which rule reached a new edition](edition.md) ·
[See which evidence a reviewer requested](access.md) ·
[Ask 10,000 agents to review the handoff](jury.md) ·
[Compare a reason with an identical repeat](roundtable.md) ·
[Inspect a live workshop](live-view.md) · [Revisit an author's decision](#revisit-an-authors-decision)

## Follow a long studio conversation

Use [dialogue.py](../../projects/pelican-swarm-benchmark/dialogue.py) to investigate the assignment locally without a kit, model or account.
The rehearsal uses the mixed production roster, reporting lines and the press's allowed props.
The artists are stochastic simulators. They pass drafts in both directions, sometimes open a message
without including it, and can ask the same partner again after silence or an unresolved question.
Every round reads the preceding round. Each agent gets a stable seat and a new attempt per round.
A selection of a peer draft and an adoption of the same motif are separate fields.

```sh
loop=loops/pelican-swarm-benchmark
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/pip.XXXXXXXX")
python3 "$loop/dialogue.py" --seed 17 --out "$work/report" --history "$work/all.jsonl"
head=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["revision"])' "$work/report/results.json")
python3 engine/python/itl_inference.py "$work/all.jsonl" --pin "$head" --trace 1/0
python3 engine/python/itl_inference.py "$work/all.jsonl" --pin "$head" --search attempt action eq '"ask"'
```

Omit the seed for a new draw. For a new question read the [public ledger](../../core/engine/python/inference.md)
and pass it to `editorial(ledger, Policy(first, support, require_peer), stop)`.
The two recorded policies change the first included round, minimum number of agreeing inputs and
requirement for a supplied peer draft. A timeout has no vote. Unresolved questions are excluded.
A tie goes to the first prop observed on that page. `results.json` retains each ballot and the first
supporting attempt for its winner. These are calculations over fixed replies. They cannot predict
how a new brief would change the proposals or which book readers would choose.

The compact ballot in each new report records vote counts and first occurrences for each half
of the review window, support flag and peer flag. Recount all eight combinations from a pinned
report by running the following command. The pin must come independently from the producer.

```sh
python3 "$loop/dialogue.py" --ballots "$work/report/results.json" --pin "$report_sha256" --browse "$work/votes.html"
```

Open `votes.html` to switch each setting, compare the counts on a spread and find the first
vote for a winner. The fragment in the address records the report pin, settings and spread.
A row in the terminal compares its twelve page winners with the first policy. For a different cutoff or criterion,
recreate the original inventory. The 10,000-seat rehearsal (`--size 10000 --rounds 1024`) uses
20 executives, 80 department heads, 400 supervisors and 9,500 artists. Queue that workload.
The report checks the two extreme settings with full scans of a new ledger built from the seed.
The fixed draws say nothing about how a live reader would respond.

For a full shard add `--size 1000 --rounds 512`. `--binary /path/to/itl` also tests the effect of
editing three penultimate drafts. Without `--history`, keep the small report, two-round preview and
seed. Repeat the same command with `--history` to retain every observation and compare its SHA-256
to the original revision. Start with `--show TURN/SEAT` for a late turn with many ancestors.
The [batch](dialogue-batch.json) requests four separate 16 GiB limits. Its 64 GiB aggregate ceiling
does not require simultaneous admission. The stopwatches separate capture with incremental search,
replaying two policies and full verification with a cold simulation. The first timing ends after
one round and its selection. Update latency measures the suffix query without copying the result.
Peak RSS is per Python process. The two-round preview has its own inventory pin.

### Ask about a retained production

Use [press_history.py](../../projects/pelican-swarm-benchmark/press_history.py) to inspect one private run without reading a prompt or response.
Keep the exported inventory private too. Its hashes, run IDs, models and costs can identify work.

```sh
head=$(python3 "$loop/press_history.py" "$OUT/mixed/events.jsonl" "$work/production.jsonl")
python3 engine/python/itl_inference.py "$work/production.jsonl" --pin "$head" --search attempt usd ge 0
```

Unreported cost stays unknown. A recorded parent can supply selected fields of a draft, or identify
an earlier failed attempt. The adapter distinguishes the retry link and stops at the client input hash.
It cannot establish delivery to the model. Use [replay.py](../../projects/pelican-swarm-benchmark/replay.py) separately for production integrity.

## Produce a book

From the repository root, preview the assignment on Linux with Python 3.11 or later.
This reads no kit and needs no account, network or itl executable.

```sh
python3 loops/pelican-swarm-benchmark/press.py plan --profile mixed --size 1000
```

Check `roles` for seat counts and `models` for the actual allocation. The
[profiles](../../projects/pelican-swarm-benchmark/providers.py) assign models by tier. The mixed profile splits each tier evenly.
See [the production roster](../../projects/pelican-swarm-benchmark/production.py) for team sizes and [the recorded pilot](runs/README.md)
for the historical configuration. The worker limit controls overlapping calls.

### Run an authorized production

`run` spends quota through signed-in command line clients. Each call requests low effort.
Only use this example with operator authorization for direct, resource-limited production
on those accounts. The project’s ordinary job rules still apply to other work.
Use an [itl executable](../../core/engine/cli/README.md), Cairo 1.16+, librsvg 2.46+ and DejaVu Serif.
Adjust the example paths for the authorized private kit and prepared client.
Keep the kit, model answers, evaluation data and viewers private outside this checkout.

```sh
LOOP=loops/pelican-swarm-benchmark
KIT="$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip"
ITL="$PWD/core/engine/target/release/itl"
export TMPDIR="$HOME/.cache/in-the-loop/agent-tmp"
mkdir -p -m 700 "$TMPDIR"
OUT=$(mktemp -d "$TMPDIR/pelican-demo.XXXXXXXX")
systemd-run --user --scope -q -p MemoryMax=6G -p MemorySwapMax=0 -p CPUQuota=400% -- \
  timeout 330 python3 "$LOOP/press.py" run --kit "$KIT" --itl "$ITL" --output "$OUT/mixed" \
  --profile mixed --size 10 --workers 4 --credits 14 --deadline 300
```

Open `$OUT/mixed/viewer.html`. Turn pages with the arrows. Open a pitch to inspect its query, alternatives and earlier decisions.
Try the runner-up cover to see the native receipt, unchanged spreads, and download link for the alternate PDF.
The renderer keeps the title and character fixed. The separate [scripted replay](#try-the-runner-up-cover) also tests a title change.

Use separate output folders for each profile.
For the mixed exhibition set `--size 1000 --workers 24 --credits 1100 --deadline 900` and adjust the outer limits to 12G, 800% CPU and 940 seconds.
Each worker proposes a spread. Supervisors turn groups of proposals into arcs.
Each head writes one whole candidate. The first executive chooses among the anonymous candidates, and the second revises the winner.
The manifest's winning line counts the team behind the selected draft, including the executives.
The other candidates informed selection. Team membership cannot establish which words or ideas survived.

The two controls take the same flags. With `--workflow solo` one logical author carries its draft explicitly into a self-revision call.
With `--workflow portfolio` two isolated authors finish books and a blind editor selects one unchanged.
Their calls use the executive and head tiers. Use the same credit ceiling for comparison. One practice credit covers one CLI invocation, including selection and every retry.
The cap bounds attempts, not dollars, tokens or provider-internal retries. A failed call can have two further attempts within the cap.
A hard client or quota error stops new calls. The deadline covers startup through submission, with up to 90 seconds per call.
Use the outer limit for the process tree. A hard kill can leave an unfinished record.

### Run the live workshop

Add `--workshop 10` to the swarm workflow for a peer critique and author response on every
pitch, then up to ten more question and reply rounds per team. To preview the admission limits
without using a model, run

```sh
python3 loops/pelican-swarm-benchmark/press.py plan --size 1000 --profile mixed \
  --workshop 10 --workers 48 --deadline 2000 --credits 4100
```

For a live run with authorized accounts use the private kit and a **new** private output path.
This example applies one 64 GiB ceiling to the driver and its children. Use the recorded seed
to reproduce the assignment. Model output and the number of follow-ups can vary.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
WORK=$(mktemp -d "$TMPDIR/workshop.XXXXXXXX")
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=1000% -p CPUWeight=40 -- \
  timeout 2070 python3 loops/pelican-swarm-benchmark/press.py run \
  --kit "$HOME/code/scripts/analysis/pelican-swarm-offline-kit.zip" --itl "$PWD/core/engine/target/release/itl" \
  --output "$WORK/press" --profile mixed --size 1000 --workshop 10 --workers 48 \
  --deadline 2000 --credits 4100 --start 2 --seed 2263170913874045
```

Each logical worker remembers only the handoffs listed for that turn. Every invocation starts a fresh client.
Authors rotate within a spread, across specialties and teams where available. At ten seats a worker reads
the next pitch because no two artists share a spread. Within each author model a shuffled half, rounded
down, receives a peer's choice and reason as a JSON object. The rest receive the choice string.
This varies both content and representation. KEEP, EDIT and OTHER are self-descriptions.
A supervisor can begin a choice with REOPEN to ask a seeded team member a question. Any other
prefix ends the discussion. Each subsequent chair sees the team's revisions and the entire discussion.
The last permitted answer goes to the department head even if a question remains.
The winning line describes the assigned team. Outside reviewers can also be ancestors of the chosen draft.

The event's `links` name the exact ordered fields selected for the client and any earlier failure.
A retry adds a formatting instruction without forwarding the failed reply. The last executive gets
the selected book and the selector's reason. A prepared client input leaves actual provider delivery open.

### Revisit an author's decision

Verify the workshop locally. This reopens the private files, checks the contract and calls, rebuilds
ordered handoffs against prepared bytes, and adds an independent wording check for each response.
Use new filenames outside the checkout. See the [browser guide](live-view.md) for filters, sharing
a question with a second reviewer and returning to the pitch. To export only verified call evidence,
use `press_history.py --verified "$WORK/press" "$WORK/fields.jsonl"`. Earlier productions without
field records support [metadata inspection](#ask-about-a-retained-production).

```sh
loop=loops/pelican-swarm-benchmark
python3 "$loop/workshop.py" "$WORK/press" --browse "$WORK/inspect.html" --history "$WORK/production.jsonl"
```

Choose **Who said KEEP but used a peer phrase?** or **Who said EDIT without a peer phrase?**
The check counts distinct three-word runs in the recommendation that were absent from the pitch.
It compares Unicode case-folded word tokens after removing the reply label. If the review supplied
no new phrase, overlap is unknown. Imitation, shared vocabulary and paraphrase are all possible.

[Revisit](../../projects/pelican-swarm-benchmark/revisit.py) freezes the pitch, peer recommendation and task. It independently varies the
reason, rejected alternative and original research extract. A plain recommendation is a string.
Additional fields make it an object. One cell must reproduce the original prepared input byte for byte.
Only the response is generated again. The rest of the book remains frozen. The first six successful
first-attempt response IDs in lexical order per requested model and original handoff form the sample.
The fixed shuffle interleaves eight settings per case. Only `run` makes fresh calls.

```sh
# Check the manifest pin against the one saved when production finished.
manifest=$(sha256sum "$WORK/press/submission/manifest.json" | cut -d' ' -f1)
python3 "$loop/revisit.py" plan "$WORK/press" --manifest "$manifest"
systemd-run --user --scope -q -p MemoryMax=6G -p MemorySwapMax=0 -p CPUQuota=400% -p CPUWeight=40 -- \
  timeout 670 python3 "$loop/revisit.py" run "$WORK/press" --manifest "$manifest" --trial "$WORK/variants"
# Use the Trial digest reported by run.
python3 "$loop/revisit.py" check "$WORK/press" --manifest "$manifest" --trial "$WORK/variants" \
  --pin "$trial_digest" --history "$WORK/variants.jsonl" --browse "$WORK/index.html"
```

Open `index.html` to change the three switches. The starred setting is the unchanged control for that
pitch. Choose a metric and select **Show changes only**. All eight settings use saved replies, so the
page can work without an account. The page contains private creative text. It links to the local
`inspect.html`, `serial.html`, `lookups.html` and `press/viewer.html` when present at export time.
Run the offline check with a new filename to pick up a later branch.

Use [matched cases](../../core/engine/python/inference.md#compare-matched-cases) to investigate changes
with the other two settings fixed. Use the reported revision as `head`. Replace `label` with
`repeats` to compare shared wording. The original reply is a comparator and is never forwarded.

```sh
python3 engine/python/itl_inference.py "$WORK/variants.jsonl" --pin "$head" --pairs \
  '{"kind":"reading","by":["case","alternative","research"],"arm":"reason","left":false,"right":true,"measure":"label","where":{"fresh":true}}'
```

### Follow a reader through the book

[Serial review](../../projects/pelican-swarm-benchmark/serial_review.py) gives twelve workers the entire book and a seat for each of
twelve spreads in sequence. Each worker gets their previous decisions in order and a neighbor's last
decision. The opening peer is an earlier production proposal. A request beginning DRAFT or IDEAS
brings the chosen manuscript or two earlier workers' proposals back for one more turn.
In the optional mode one of the first spread's possible proposals doubles as the opening peer.
Add `--lookups` to direct each first turn to choose a source. That comparison uses a distinct opening peer.
Both use fresh restricted clients and explicit context. They leave the original production unchanged.

```sh
systemd-run --user --scope -q -p MemoryMax=64G -p MemorySwapMax=0 -p CPUQuota=500% -p CPUWeight=40 -- \
  timeout 670 python3 "$loop/serial_review.py" run "$WORK/press" "$WORK/serial" --credits 330 --deadline 600
# Offline, use the events_sha256 reported by that branch.
python3 "$loop/serial_review.py" verify "$WORK/press" "$WORK/serial" --pin "$events_digest" \
  --history "$WORK/serial.jsonl" --browse "$WORK/serial.html"
```

The serial browser numbers the combined production and branch in order. Its fragment uses the combined
digest. The exported ledger identifies the two source files separately and records each selected field.
Private input and response files are needed to verify a branch. Never send them along with a question.

### What reaches a contestant

[Issuance](../../projects/pelican-swarm-benchmark/issue.py) checks the pinned ZIP. [Packet preparation](../../projects/pelican-swarm-benchmark/packet.py) rechecks the shared Pilot 0.1 copy under the output parent and creates a fresh assignment.
The host reads SQLite in immutable mode and supplies small extracts from five deterministic queries.
Cache keys include the database hash, SQL and parameters. Evidence records include hits, rows, digests and byte counts.
Use `--no-research` for a paired run withholding all extracts. The kit still supplies the common assignment.
The photos are verified with the packet and stay out of the text-only illustration track.

[Clients](../../projects/pelican-swarm-benchmark/providers.py) work in fresh scratch directories. They get only the round card, assigned role, applicable extracts and selected handoffs.
Claude uses restricted mode and an empty tool list. Codex ignores user config and disables shell, apps, plugins, browser, delegation and web search.
Antigravity uses a sandboxed text agent with tool restrictions. Reported tool calls on the streamed clients invalidate the response.
These are client controls for a trusted demonstration with remote inference. They do not establish host network isolation.
Keep externally scored competitions on a separately enforced metered inference boundary.

### What the press keeps

- `contract.json` records the roster, CLI versions, effort, source pins, packet and limits before dispatch.
  `calls/` retains private prompts and answers. `events.jsonl` records parents, decisions, elapsed time, usage and hashes.
- `submission/` has the anonymous 13-screen PDF, SVG sources, screen transcript, agent-directed scenes, credits and expense manifest.
  Art is a fixed vocabulary of original vector shapes. The renderer reflows whitespace. It cannot depict every story detail.
- `run.json` holds the manifest pin. `replay/` holds the native history, receipt, alternate PDF and separate timing ledger.
  A cold run redraws all 13 screens and writes sources. Reuse feeds verified screens directly into assembly. The PDFs must match byte for byte.
  These timings cover local rendering, with zero new model calls. The locks detect changes relative to trusted run records.
- For a new generation give a new directory and `--start` number. Keep the old ledger intact.
  `python3 "$LOOP/replay.py" --itl "$ITL" "$OUT/mixed"` checks a retained book, calls and receipt without contacting providers.

## Compare the runs

For published observations, start with [the public report](runs/README.md).
To review saved runs locally, set `OUT` to the authorized private directory outside the checkout
containing the two productions and their panel. Use fresh filenames for both private outputs.
Neither reader calls a model.

```sh
LOOP=loops/pelican-swarm-benchmark
(umask 077 && set -C && python3 "$LOOP/meter.py" "$OUT/mixed" "$OUT/solo" "$OUT/match" > "$OUT/resources.md")
python3 "$LOOP/gallery.py" "$OUT/index.html" "$OUT/mixed" "$OUT/solo" "$OUT/match"
```

Omit `"$OUT/match"` from both commands to inspect the productions before any panel runs.
The keep score is 100 × (swarm selections − comparator selections) / assignments, including neither and unfinished.
Other-cover choices and follow-ups have their own denominators. Check `results.json` and `report.md` before interpreting a comparison.
A single pair checks the machinery. More votes on the same production cannot establish a method advantage.

### Commission a new panel

The panel spends quota on fresh, blinded model calls in balanced order for complete books, covers,
the alternate cover and predicted rereading. Only text and scene directions reach the judges.
These are simulated choices. They measure no human preferences or sales.
With operator authorization, freeze both submissions first. Use the same vehicle and start.
Set `OUT` to their private parent. Choose an unused panel directory.
This one pair spends six to eight calls.

```sh
LOOP=loops/pelican-swarm-benchmark
python3 "$LOOP/panel.py" "$OUT/mixed" "$OUT/solo" "$OUT/match" --pairs 1 --judge codex
```

For the proposed pilot, use the [kit and client paths](#run-an-authorized-production).
Preview `python3 "$LOOP/pilot.py" plan "$OUT/season" --kit "$KIT" --itl "$ITL"`.
Replacing `plan` with `run` makes **27 books and 18 panels**, using three starts each for bicycle, ferry and scooter.
Scooter is the third practice vehicle and is public in the source. The default ten pairs give 20 keep assignments per matchup plus separate cover and follow-up calls.
All production precedes evaluation. `schedule.json` and `outcomes.json` retain failed and unpaired entries. Use `--size 10` or `--size 100` throughout one pilot.

### Tune concurrency

`--workers` bounds overlapping CLI processes independently of team size. Repeat the same profile, workflow, hardware and limits at several worker counts.
Inspect the gallery’s activity traces and compare throughput, CPU time, peak sampled RSS, minimum available host memory, per-model p95 latency and failed calls.
`resources.json` and `samples.jsonl` cover the driver and descendants through replay. Host load includes other work.
RSS can double-count shared memory and miss short spikes. Token counts use each CLI's reporting conventions. Cache reads are separate from uncached input.
Missing costs stay unknown. USD coverage identifies how many calls reported a price. Local CPU time is unpriced.

## Try the runner-up cover

From the repository root with [itl](../../core/engine/cli/README.md) on PATH and Python 3.11 or later, run

```sh
export PYTHONPATH="$PWD/engine/python"
python3 loops/pelican-swarm-benchmark/studio.py
python3 loops/pelican-swarm-benchmark/studio.py --retitle
```

To work elsewhere copy [studio.py](../../projects/pelican-swarm-benchmark/studio.py) into an empty folder and run `itl python .` there.
Two scripted artists offer a bell and a moon. The editor originally chose the bell.
The alternate decision changes the cover and reopens assembly.
Equal title bytes keep the opening and closing spreads usable.
With a new title those two spreads need another pass. The other ten rely only on the assignment.
The native selection and independent client check run before printing the history and receipt pins.
This is an editorial dependency exercise. It generates no finished book, model calls, sales or preference evidence.

## Issue a practice assignment

The optional Pilot 0.1 kit stays with the organizer. Supply the original ZIP and a **new directory outside the checkout**.
Replace these practice terms with the same frozen terms for every entrant.

```sh
python3 loops/pelican-swarm-benchmark/issue.py "$KIT" "$ENTRANT" \
  --vehicle bicycle --cost-cap '100 credits' --rate-card 'practice v1' \
  --deadline '30 minutes' --tool-manifest 'practice tools v1' --submission-contract 'practice v1'
```

[issue.py](../../projects/pelican-swarm-benchmark/issue.py) pins the archive, copies eight named packet files, verifies their checksums and fills only the common part of the round card.
Keep the three printed SHA-256 values with the run. Mount only `packet/` and `assignment.md` read-only in an isolated workspace.
A host can share one verified copy of the database. Give each entrant separate scratch space and disable external access.
Issuance supplies files only. The organizer must enforce isolation, budgets and deadlines.
Treat catalog text as data. Keep plans, examples, retail material, evaluations and the rest of this repository outside.
Never put the ZIP or organizer records in a public run log.

## First benchmark contract

- Hold prices, models, tools, renderer, packet, clock and illustration track fixed. Compare a revising solo author, isolated candidates with a blind editor selecting one unchanged book, and a communicating team. Charge selection, retries and cached work. Count failures.
- Lock one anonymous cover and twelve illustrated spreads, matching screen transcript, sources, credits and expense manifest before evaluation. For each decision retain its parents, input and output hashes, queries and row references, alternatives, choice, short reason, agent and model versions, cost and elapsed time. Pin returned bytes. A fresh generation gets a new branch and ledger.
- Pair by vehicle and independent start. Show both complete books in balanced order to consenting adult caregivers before revealing teams. Count fulfilled keeps for each book, neither and unfinished. Report 100 times the difference in keeps divided by **all assignments** alongside raw counts. Keep covers, visitor votes, repeat reading and sales separate. No personal records belong here.
- Use the three workflows across three vehicles and three starts for the proposed 27-book pilot. Treat a thousand-agent run as an exhibition until repeated under matched conditions. Replay explains provenance. Preference needs independent observations.
