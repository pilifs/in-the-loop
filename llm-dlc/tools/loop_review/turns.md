# Which reply belongs to this prompt?

A prompt change in the second turn of a session makes its old reply unusable.
Even if the third turn gets exactly the same instruction, its context may have changed.
[Review the signed observations](turns.py) in order and trace each lost reply back to the first unsupported turn.
A separate session on another run can still carry its observations.

## Open a fork from a teammate

Use Python 3.11 or later with cryptography 40 or later.
This example contains eight [stand-in](../codex_standin.py) observations.
It needs no checkout history, private text, model or network.

```sh
python3 llm-dlc/tools/loop.py turns --example --html turns.html \
  --expect 75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e
```

Open **Blocked** and inspect turns 3, 5 and 7.
The first two lead to the proposed prompt change at turn 2.
Turn 7 leads to the broken stream at turn 6.
Its reply has a valid local completion on the original session but the reader cannot establish the prior context.
Select **Retained** for the three observations that remain available.

## Review a selection from a script

Use `SignedTurns.open(packet, pin)` with bytes from a teammate and an independently obtained SHA-256.
It checks the entire ordered selection before returning it. An optional third argument supplies other `(packet, pin)` pairs for the same selection.
For a local sequence of original receipts, use `SignedTurns(receipts)`.
This example reopens the stand-in selection and verifies that sharing the same edit preserves every byte.

```sh
PYTHONPATH=llm-dlc/tools python3 - <<'PY'
from loop_review import digest, turns

receipts, proposal = turns.example()
packet = turns.pack(receipts, proposal)
assert digest(packet) == turns.EXAMPLE
history, edit = turns.SignedTurns.open(packet, turns.EXAMPLE, interruptions=True)
assert history.share(edit) == packet
print(history.sha256, history.turn(2)["status"])
print(history.compare()["summary"])
print(history.compare(edit, survey=True)["summary"])
print(len(history.interruptions()["selected"]))
PY
```

The selection retains the original receipt bytes in memory. Edits and reports do not change them.
Opening a fork authenticates the original observations. Use `compare` to check whether an edit has the context it needs.
To verify disclosed text, pass local files in `history.compare(edit, openings=[(2, "proposal", text_path, proof_path)])`.
Use an integer turn number and the same roles as [the command](#verify-a-selection).
The result keeps a copy of the edit and lists just the verified numbers and roles. A list copied from an earlier report cannot stand in for the files.
The lower-level `unpack` checks the transport only. Always verify its receipts before relying on a result.
For a growing input where only incomplete receipts need to be kept, use the [streaming producer](#produce-updates-as-receipts-arrive).

## Follow interruptions without the full selection

An operator can disclose just the original receipts whose local adapter reported an interruption or supplied no signed close.
The eight-turn example discloses turn 6. The proposed edit and the seven other receipts stay out of the packet.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/interruptions.XXXXXXXX")
tool=llm-dlc/tools/loop.py
python3 "$tool" turns --example --interruptions "$out/first.loop"
python3 "$tool" reader "$out/reader.pyz"
root=b43812f624783e7619701b05428f6f7ac831efbdee9ff9633f71c945eebbf0d6
python3 "$out/reader.pyz" turns --follow "$out/first.loop" "$root" \
  --expect 90e65e47de599faaf28d5a419db15bb9062f81649a7ed7c8ba90228483a515af
```

For your own private receipts, use the same ordered input list as an ordinary turn review.
The producer prints the interruption root pin on standard error. Give it to the recipient over a trusted channel.
With additional receipts, pass the whole extended list and add `--since N`, where N is the **total** turn count in the previous cut.
The producer checks the full list again. Only new matches and a short path covering both cuts travel.
Even an update with no matches needs a new pin if the history grew.

A recipient with an initial packet, an update and both independent root pins can combine them offline.

```sh
python3 reader.pyz turns --follow first.loop "$first_root" --follow update.loop "$next_root" \
  --interruptions combined.loop --json
python3 reader.pyz turns --follow combined.loop "$next_root"
```

Repeat `--follow` in order for several updates. The combined packet can replace the earlier packets for this review.
The reader checks every disclosed signature and projected stream, predecessor consistency among the visible turns and the [append proof](../../../engine/README.md#follow-only-new-matches).
An unconfirmed start says only that no signed close was supplied.
A later close changes the bytes of that receipt. Start a new selection if a previously included start acquires a close.
Appending a newly signed attempt instead preserves the original record.

**Scope and privacy.** A root commits to the selected range and its labels. The exporter may misclassify hidden turns or omit whole attempts.
A recipient needs the full selection to audit that classification.
The report gives one-based turn numbers, statuses, reasons, receipt digests, local signer fingerprints and visible context gaps.
It supplies no historical answers for replay. The signatures establish neither provider identity nor completeness of the underlying session.
Treat even a single disclosed receipt as private. It can reveal linkable commitments, request metadata, times and tool activity.
No prompt, reply text or opening file is needed.

**Format.** A canonical `factory-turn-interruptions/v1` packet holds `schema`, `root`, `since`, `selected` and `hidden`.
Each original record commits to the SHA-256 of the exact LF-terminated signed receipt bytes, with label 0 for complete or 1 otherwise.
The root pin is SHA-256 of the canonical JSON array containing the schema string and the root, without a final newline.
Each selected entry contains the zero-based position and the original array of signed frames.
A first packet has `since=0` and an ordinary selection proof. Later packets use the previous count and a suffix proof for bit 1.
The report pin from `--expect` covers the reconstructed result and is independent of the number of updates.

## Produce updates as receipts arrive

Use `turns --stream-interruptions` on a local pipe when the ordered list keeps growing.
It reads **private** receipt bytes. Only the interruption packets and their commitments leave the process.
This example verifies all eight stand-in turns in three batches and checks the same report as a full import.

```sh
export PYTHONPATH=llm-dlc/tools
python3 - <<'PY' | python3 llm-dlc/tools/loop.py turns --stream-interruptions | python3 -c '
import json, sys
from loop_review import digest, encode, turns
updates = [json.loads(line) for line in sys.stdin]
assert [u["count"] for u in updates] == [3, 6, 8]
report, _ = turns.follow((u["packet"], u["rootSha256"]) for u in updates)
assert digest(encode(report)) == "90e65e47de599faaf28d5a419db15bb9062f81649a7ed7c8ba90228483a515af"
print(report["interrupted"], "interrupted,", report["withheld"], "withheld")'
from loop_review import encode, turns
receipts, _ = turns.example()
for start, end in [(0, 3), (3, 6), (6, 8)]:
    batch = [raw.decode("ascii") for raw in receipts[start:end]]
    print(encode(dict(first=start, receipts=batch)).decode("ascii"))
PY
```

Send one canonical JSON object per line, with a final LF. `first` is the number of accepted turns so far.
`receipts` is a nonempty array of strings containing the exact signed files, including their line endings.
Each attempt number must fit in an unsigned 64-bit integer.
Each successful line returns `count`, the ordinary `historySha256`, a v1 `packet` starting at `first` and its `rootSha256`.
A receiver on another machine needs these root pins through an independent trusted channel.
After an invalid batch the response has `refused: true`, the unchanged count and history pin (null before the first batch).
Correct the batch and continue at that count. The exit status is 1 if any line was refused.

In a script, keep one `turns.Publisher()` per ordered selection and a single writer.
`append(first, receipts)` takes immutable bytes and returns a missing-context flag for each accepted receipt.
Call `interruptions(since)` to answer a peer at a previous count, or `interruptions()` for the whole selection.
The [Rust log](../../../engine/README.md#check-missing-predecessors) keeps the commitments. The adapter retains only interrupted and unconfirmed receipt bodies between calls.
The portable implementation rechecks the compact links and rebuilds the tree without rereading earlier signatures.
There is no durable cursor. Keep the original files to reconstruct the selection on restart and check its history pin before continuing.

## Check a recovered prompt edit

Use the original signed selection to rebuild an [engine journal](../../../engine/README.md#fork-a-prompt).
This is an optional, private projection. A teammate with the portable reader can reproduce every byte without Rust.
The same options work with `--fork` or an ordered list of receipts.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/turns.XXXXXXXX")
tool=llm-dlc/tools/loop.py
pin=db5adc3190d110a19a261789937cd4cd1ec252ce4fb7a794bce77916f4d507ed
python3 "$tool" turns --example --save-journal "$out/turns.itl" --expect "$pin" --html "$out/trace.html"
python3 "$tool" reader "$out/reader.pyz"
python3 "$out/reader.pyz" turns --example --check-journal "$out/turns.itl" --expect "$pin"
```

Use `--trace` for the same comparison without a journal file.
Select **Changed receipts** in the page. Turn 2 proposes the only new request.
Turn 5 keeps its own prompt but loses the context for its answer. Follow the blocker to turn 2.
The two SHA-256 values under **Receipt and full SHA-256 digests** identify the original and proposed replay decisions.
These are local computations. Only the imported frames carry adapter signatures.

* The journal contains the original request and reply commitments, dense context numbers, decisions and state. Changing the proposal leaves the file unchanged. It contains no prompt, reply text or proposed effect.
* The native reader recovers the whole baseline before comparing a prompt. For edits beyond the first 256 turns it also restores a snapshot before the group containing the edit. It checks the recovered state against a full scan and each proposed receipt against a separate replay from turn one.
* The standalone reader constructs the same journal and receipts by full replay. Both readers compare a supplied file byte by byte through EOF. A journal by itself cannot establish the source of the observations. Supply the signed frames and an independent report pin.
* With `--json`, `journal.head` pins the final group. `sha256` covers the whole file. `beforeState` and `afterState` commit to the final map of blocked contexts. Each `receipts` pair compares the two arms in selection order. The `requests` pairs give zero-based engine offsets and proposed request commitments. Displayed turn numbers start at one.
* A trace accepts 1 to 16,384 turns to bound the total size of repeated state records. An ordinary comparison keeps its existing range. No replay dispatches any request.

## Which prompt should I revisit?

Ask which original replies would need new evidence for each possible change.

```sh
python3 llm-dlc/tools/loop.py turns --example --survey --html survey.html \
  --expect bbdc110fd7e8bcda732cf0c7b8ff9377947393d748897911a9f1b02525672bd8
```

Six original replies have adequate context.
Changing turn two loses replies 2, 3 and 5. Changing turn four instead loses 4 and 8.
The survey starts each edit from the original receipts. Turn six was interrupted. Turn seven has a signed reply, but its earlier context is missing.
Both are excluded from the survey.
Select a turn to see the effect of changing its prompt alone, then follow a link to see which later context depends on it.
The selected fork still has its own comparison. `--check` applies to that comparison.

With `--json`, `survey.lostReplies` has one list per turn in review order.
A nonempty list starts with the edited turn's one-based number. Later numbers are the additional original replies lost.
An empty list means the original reply lacked support.
The survey accepts at most 2,048 turns because one long chain can produce a quadratic result.
Keep the complete selection for ordinary comparisons, including all earlier context.
Use the same flag when checking a survey digest in a detached reader.
No new request is sent, and the survey cannot predict what a fresh response would say.

## Try it without a model

From the repository root, these commands run the real adapter with the [test client](../codex_standin.py) in a new private directory.
Use Python 3.11 or later with cryptography 40 or later.
The stand-in makes no model calls. It answers twice and breaks its third stream.

```sh
tools="$PWD/llm-dlc/tools"
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/turns.XXXXXXXX")
python3 "$tools/loop.py" reader "$work/reader.pyz"
cd "$work"
printf '%s' 'Compare the two rules.' > original.txt
printf '%s' 'Compare the two rules and identify every missing receipt.' > edit.txt
session=$(python3 -c 'import uuid; print(uuid.uuid4())')
for turn in 1 2 3
do
    env -i PATH=/usr/bin HOME="$work" TMPDIR="$work" AGENT_CLIENT_HOOKS=off \
      CODEX_HOME="$work/home" AGENT_CLIENT_STATE="$work/state" CODEX_STANDIN_STATE="$work/fake" \
      AGENT_CLIENT_CODEX="$tools/codex_standin.py" CODEX_STANDIN_MODES=ok,ok,truncated \
      FEATURE_LOOP_TURN_RUN=single-example FEATURE_LOOP_TURN_LEG=1 FEATURE_LOOP_TURN_KIND=cycle \
      FEATURE_LOOP_TURN_CYCLE="$turn" FEATURE_LOOP_TURN_RECEIPTS=1 python3 "$tools/agent_client.py" run --client codex \
      --session "$session" --model gpt-6.3-astra --effort high --sandbox read-only - \
      < original.txt > "$turn.out" || break
done
cp state/attempts/"$session"/*.turn.loop state/attempts/"$session"/*.prompt.open .
python3 reader.pyz turns *.turn.loop
python3 reader.pyz turns *.turn.loop --open 1 prompt original.txt 001-*.prompt.open \
  --at 1 --prompt edit.txt 001-*.prompt.open --html review.html
```

The baseline retains two replies and leaves the third unknown.
Open **Blocked** in the edited comparison and follow the second turn back to the first.
Try `original.txt` in place of `edit.txt` to recover the baseline decisions.
The browser contains only projections. It never asks a client to try the new prompt.

## Which jobs came from the affected turns?

Given an ordered turn selection and a private job capture, find the jobs linked to replies lost by a prompt change.
A changed reply leaves those submissions open. The comparison cannot predict what the new agent would submit or how the worker would respond.

```sh
python3 llm-dlc/tools/loop.py capture jobs.loop --rev "$revision"
python3 llm-dlc/tools/loop.py turns --fork proposed.loop "$fork_pin" \
  --jobs jobs.loop "$job_history_pin" --trace --survey --html impact.html
```

Use the capture's history digest as `job_history_pin`. A recipient should check both pins through a trusted channel.
The same `--jobs HISTORY SHA256` works with individual signed receipts or with the standalone reader.
A shared prompt fork and the engine journal contain no job history. Keep the capture private.
The optional `jobs` section of the report uses one-based job positions in that exact capture.
No job name, source path or submitting session is copied from the capture to the report.

A link requires a unique signed work cycle in the selection with the exact run commitment, leg and cycle.
Its observed thread must agree with the submitting session under the same thread encoding.
A summary never competes with a work cycle. Competing work attempts disqualify the coordinate even if one thread matches.
A missing thread on either side, an older capture without comparable commitments or a different thread leaves the job unlinked.
In a new capture, the private job-session digest and thread commitment come from the same submitted name.
The reader rejects conflicting pairs across the capture. It cannot check the name itself or infer an absent commitment from another job.
The reader never guesses a run alias or uses arrival times.
These are local claims. A session override, omitted attempt or client that discards the marker can limit attribution.
The signed frames attest only to the client observation. A match does not attest to a specific command or job execution.

* `jobs.rows` lists each linked job's observed status and submitting turn. Its `context` is `retained`, `lost` or already `unsupported` in the original replay. For a loss, `cause` identifies the earlier prompt to inspect.
* `jobs.unlinked` lists the other positions by reason. The summary counts missing results and import gaps separately. `--check` additionally requires a result and a retained submitting turn for every job, with no source gaps. A recorded failure still counts as a result.
* With `--survey`, `jobs.survey` gives the number of jobs and historical passes linked to newly lost replies for each original prompt edited alone. Several jobs can belong to the same reply. The coordinated comparison counts each job once.

### Try the link on the stand-in

Continue in the [stand-in directory](#try-it-without-a-model). This example assigns **synthetic** jobs and statuses to the observed cycles, without running a worker.
It includes two jobs on the second turn and an older submission with no turn.

```sh
job_history_pin=$(PYTHONPATH="$tools" python3 - <<'PY'
from pathlib import Path
from loop_review import digest, files, turns

rows, _ = turns.read(sorted(Path(".").glob("*.turn.loop")))
jobs = []
for n, cycle in enumerate([1, 2, 2, 3], 1):
    jobs.append(dict(id=f"example-{n}", run="single-example", status="failed" if n == 3 else "passed",
                     submissionTurn=dict(leg=1, cycle=cycle, sessionSha256=digest(b"example")),
                     submissionThreadSha256=rows[0]["thread"]))
jobs.append(dict(id="legacy", gap="missing receipt"))
print(files.save("jobs.loop", dict(schema=files.HISTORY, revision="a"*40, sourceGaps=0, jobs=jobs)))
PY
)
python3 reader.pyz turns *.turn.loop --at 1 --prompt edit.txt 001-*.prompt.open \
  --jobs jobs.loop "$job_history_pin" --survey --html jobs.html
```

The edit loses the replies behind three submissions, including two synthetic passes.
The broken third stream was already unsupported. The legacy job stays unlinked.

## Send a fork without disclosing the prompts

In the example directory created above, export an edit with the original signed frames.
The file contains the selected position and proposed commitment.
Neither the text, private openings, original files from the attempt directory nor the sender's local verdicts go into the fork.
The session and run references, tool event counts and timing still make it private.

```sh
python3 reader.pyz turns *.turn.loop --at 1 --prompt edit.txt 001-*.prompt.open --share candidate.loop
```

Keep the printed fork SHA-256 and report SHA-256.
A teammate with a trusted reader can use the fork and those two pins.
The fork digest covers every byte including the final newline.
The report digest covers the recomputed comparison including any openings checked in this invocation.
Exchange pins independently. Sharing requires no service and this command sends nothing.

```sh
python3 reader.pyz turns --fork candidate.loop FORK_SHA256 --expect REPORT_SHA256 --html received.html
```

The [reader](turns.py) requires canonical frames, verifies each original signature and replays the completion and dependency rules.
The adapter signed the original observations. The proposal is the reviewer's assertion.
An opaque proposed commitment permits checking the consequences of a different request.
It cannot establish what the proposed text says or even that its author knows a matching opening.

To confirm the proposed text locally, the original reviewer can run the following command.

```sh
python3 reader.pyz turns --fork candidate.loop FORK_SHA256 --open 1 proposal edit.txt 001-*.prompt.open
```

This changes the report digest because it adds a local check.
The edit and original prompt share the same nonce so their commitments can be compared for equality.
Keep the prompt opening private unless **both** texts are eligible for disclosure.
A reply has a separate opening.
The [eight-turn example](examples/turns.loop) is a fork in this same format.
Its SHA-256 is `a15164db4fa5899fb8327197858a8afe6607e4f4a05d5e855cafe3b81253af85`.

## Combine prompt edits on one history

Two reviewers may change prompts in different sessions that later share the same run.
Comparing each edit alone can count some lost replies twice.
Combine their pinned forks to find which requests could be made together and which need a new earlier reply.

```sh
python3 reader.pyz turns --fork first.loop "$first_pin" --combine second.loop "$second_pin" \
  --survey --trace --share together.loop --html together.html
```

Both forks must contain exactly the same original receipts in the same order.
Each file needs its own trusted pin. Repeat `--combine` to add another fork.
An identical proposal at a shared position counts once. Conflicting proposals stop the review.
Open the combined file with its new pin and the same report options.

To make a coordinated proposal locally, use `--edit TURN TEXT OPENING` once per selected turn.
For example, in the [stand-in directory](#try-it-without-a-model), try changing the first two prompts in one session.

```sh
python3 reader.pyz turns *.turn.loop --edit 1 edit.txt 001-*.prompt.open \
  --edit 2 edit.txt 002-*.prompt.open --trace --share pair.loop --html pair.html
```

**Only turn 1 proposes a request.** Select **Proposed prompts** in the page and inspect turn 2.
Its proposed prompt remains visible. Its request and reply cannot be established until the new context is known.
The journal receipt binds the proposed input even when blocked. The stored journal always contains only the originals.
Use `--open N proposal TEXT OPENING` to check each local proposal separately.

An edit must have its context in the original selection. A gap or earlier interruption in the original still prevents the edit.
An interruption on the target itself leaves its request eligible for comparison.
Changing a prompt to identical bytes preserves its request, subject to the other edits on the branch.
The survey still reports each edit separately. Its union of lost supported replies must agree with the combined replay.

The v1 fork and report formats stay in use for zero or one proposal.
In `factory-turn-fork/v2` and `factory-turn-review/v2`, `proposal` is an array of at least two objects with keys `at` and `prompt`.
Positions are one-based, unique integers in increasing order. Each prompt is a lowercase SHA-256 commitment.
The old signing, ordering and opening rules still apply. Anyone can propose a new commitment. Only the original frames have adapter signatures.

### Reproduce a coordinated review without private openings

These two synthetic commitments stand for distinct proposed requests. They make no claim about prompt text.
The first fork is the packaged example with its own edit at turn 2.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/combined.XXXXXXXX")
PYTHONPATH=llm-dlc/tools python3 - "$out" <<'PY'
from pathlib import Path
import sys
from loop_review import digest, turns

receipts, _ = turns.example()
proposal = [dict(at=4, prompt=digest(b"independent edit")), dict(at=5, prompt=digest(b"blocked edit"))]
Path(sys.argv[1], "other.loop").write_bytes(turns.pack(receipts, proposal))
PY
tool=llm-dlc/tools/loop.py
report=4b2cbfe048ab4f1230643193e2bce9104ab7d08e35a3ffce687d42ec3da9d709
python3 "$tool" turns --example \
  --combine "$out/other.loop" 4f3a89ef4d1feb1c62088b652e7fddb2682e3f98a43a1171279bdc6083f5ac1a \
  --share "$out/together.loop" --survey --trace --expect "$report" --html "$out/together.html"
python3 "$tool" reader "$out/reader.pyz"
python3 "$out/reader.pyz" turns \
  --fork "$out/together.loop" be5164ce94579056e91fab353a23913ebe11d762e5730433a868bfbe153f186e \
  --survey --trace --expect "$report"
```

Turns 2 and 4 need new replies. Turn 5 depends on turn 2, even after proposing its own change.
Only the original answer at turn 1 survives. The interrupted turn 6 still blocks turn 7.

## Choose which edits to keep

Continue with the [combined fork](#reproduce-a-coordinated-review-without-private-openings).
Suppose you want to retain three of the six usable replies. Keeping edits 2 and 5 requires only one new request because 5 waits for 2.
Keeping 4 and 5 also retains three replies, but both edits can request new work immediately.
The following comparison checks all eight subsets, then exports the seventh choice for a teammate.

```sh
printf '%s\n' '[[],[2],[4],[5],[2,4],[2,5],[4,5],[2,4,5]]' > "$out/choices.json"
parent=be5164ce94579056e91fab353a23913ebe11d762e5730433a868bfbe153f186e
choices=c3bd6bdab669e61ef9512d884f7d111c39775808921f8822c807d97fdc528d13
python3 "$tool" turns --fork "$out/together.loop" "$parent" --sweep "$out/choices.json"
python3 "$tool" turns --fork "$out/together.loop" "$parent" --sweep "$out/choices.json" \
  --expect-sweep "$choices" --select 7 --survey --trace --share "$out/chosen.loop"
python3 "$out/reader.pyz" turns --survey --trace \
  --fork "$out/chosen.loop" 4f3a89ef4d1feb1c62088b652e7fddb2682e3f98a43a1171279bdc6083f5ac1a \
  --expect 6ea2bda9e5932054043b5853ca859b9d8ae9b850f240c04f871354c2974096a8
```

Each array selects **all** edits to keep in that alternative. Use ascending one-based turn numbers from the proposal, without repeats.
An empty array restores the original. Each alternative starts from the original receipts. The sweep accepts 1 to 4,096 alternatives.
It avoids listing every lost reply and can compare histories longer than the survey limit.
Use `--select` for the ordinary review, including any text openings, journal checks, HTML or export. The selected alternative must agree with full replay before any file is written.

With `--json`, the `factory-turn-sweep/v1` report lists the original coverage and the alternatives in input order.
Each choice gives its complete proposed commitments, retained, fresh, dependent and unknown counts, and the first turn requiring a fresh request or null.
With [job evidence](#which-jobs-came-from-the-affected-turns), the report also gives original submission coverage, unlinked positions by reason and each choice's newly affected jobs and passes.
Each job counts once, even when several edits reach it. No new action is authorized or dispatched.
`sweepSha256` covers the canonical report excluding the digest field itself. It binds the history pins and the alternatives actually examined.
The selected fork contains just that proposal and the original frames. To repeat the entire sweep, share the parent, menu and any separate job capture privately with their trusted pins.

### Compare alternatives in a script

`SignedTurns` builds its index on the first query. Reuse it for `changes`, `survey`, `sweep`, `select` and `compare`.
The script accepts complete proposals, so two choices can even propose different commitments at the same position.
For a private job capture pass `jobs=(path, job_pin)` to both `sweep` and `select`.

```sh
PYTHONPATH=llm-dlc/tools python3 - <<'PY'
from loop_review import digest, encode, turns

receipts, edit = turns.example()
history = turns.SignedTurns(receipts)
later = dict(at=5, prompt=digest(b"synthetic replacement"))
proposals = [None, edit, later, [edit, later]]
sweep = history.sweep(proposals)
for row in sweep["choices"]:
    print(row["number"], row["recorded"], row["fresh"], row["first"])
chosen = history.select(proposals, 4, expect_sweep=digest(encode(sweep)))
assert chosen["rows"][4]["blockedBy"] == 2
assert history.changes(chosen["proposal"]) == history.changes(edit)
assert history.share(chosen["proposal"]) != history.share(edit)
PY
```

This last comparison has identical decisions under two distinct proposals. The sweep retains the blocked edit's commitment.

## Keep comparing while the run grows

Suppose the edit at turn 2 initially costs one reply. Does it still look as cheap when the next six turns arrive?
Start a comparison on the two signed receipts. Each update checks only the new signatures and returns the same counts as reopening the whole selection.

```sh
PYTHONPATH=llm-dlc/tools python3 - <<'PY'
from loop_review import digest, encode, turns

receipts, edit = turns.example()
proposals = [None, edit]
original = turns.SignedTurns(receipts[:2])
watch = original.watch(proposals)
for end in (2, 5, 8):
    first = watch.count
    if first < end:
        watch.append(first, receipts[first:end])
    report = watch.sweep()
    before, after = report["choices"]
    print(end, before["recorded"] - after["recorded"], digest(encode(report)))
    assert report == turns.SignedTurns(receipts[:end]).sweep(proposals)
assert len(original) == 2
assert len(watch.interruptions()["selected"]) == 1
PY
```

By turn 5 the edit costs three replies. The interruption at 6 blocks turn 7 even on the original.
The final sweep SHA-256 is `b5ab689aeefab5d8a6bc144f6730508207a340c0c57278eb1f2f1be7c7b86b61`.
The last assertion in the loop is a full check. Leave it out on the fast path.
The same writer can issue [interruption packets](#produce-updates-as-receipts-arrive) for the originals at any accepted cut.

To run the comparison over a private pipe, prepare this two-turn fork and feed it the remaining receipts.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/growing.XXXXXXXX")
PYTHONPATH=llm-dlc/tools python3 - "$out" <<'PY'
from pathlib import Path
import sys
from loop_review import digest, encode, turns

out = Path(sys.argv[1])
receipts, edit = turns.example()
packet = turns.pack(receipts[:2], edit)
(out / "start.loop").write_bytes(packet)
(out / "pin").write_text(digest(packet))
(out / "choices.json").write_bytes(encode([[], [2]]))
with (out / "updates").open("wb") as stream:
    for first, end, pin in [
        (2, 5, "bc9dbe9abcee98c0d361c36ebd9eae68b8ac91f3a9979a13884d203065f74ae7"),
        (5, 8, "1f94f2feb32668672349259bd2ed720831118db4ed175eda8f029ec2488dbcdb"),
    ]:
        batch = [r.decode("ascii") for r in receipts[first:end]]
        stream.write(encode(dict(first=first, parentSha256=pin, receipts=batch)) + b"\n")
PY
python3 llm-dlc/tools/loop.py turns --fork "$out/start.loop" "$(cat "$out/pin")" \
  --sweep "$out/choices.json" --stream-sweep < "$out/updates"
```

The first output line is the ordinary JSON sweep on the starting selection. Use `--expect-sweep` to require its digest before any output.
For each input line supply the accepted count as `first`, the latest **sweep** digest as `parentSha256` and a nonempty array of original receipt strings.
Use canonical JSON and LF as above. The parent binds the exact menu as well as the history.
A refusal returns `refused: true`, the unchanged count and both digests. Correct the batch at that same position. Any refusal makes the final exit status 1.
The pipe accepts no file paths or client commands in an update.

Keep one writer per comparison. Choose all edits on the initial prefix. Each attempt number must fit in an unsigned 64-bit integer.
Keep the original files to restart, change the menu, replace a job capture or open a detailed fork at a later cut.
For an independent check on that cut, use the full selection with the same proposals and compare the returned sweep digest.
The adapter signatures cover individual observations. The choice and order of receipts and any omissions remain the supplier's responsibility.

### Follow the jobs behind a growing comparison

Add `--jobs jobs.loop "$job_history_pin"` when starting the pipe, or use `original.watch(proposals, jobs=("jobs.loop", job_history_pin))`.
The reader checks the [private job capture](#which-jobs-came-from-the-affected-turns) once.
The first output has a new sweep digest because the capture is part of the comparison.
Always use the latest output's `sweepSha256` for the next update. The pins in the example above apply only to the comparison without jobs.

Read the submission coverage alongside each alternative's `lostJobs` and `lostPasses`.
A later signed work cycle can supply a missing link. A competing cycle can also disqualify a previously unique link.
For example, if two passes would lose context and a competing attempt appears for the first one, only one pass now has a known loss.
The other job moves to `jobs.unlinked["ambiguous cycle"]`. It has no established submitting turn.
A lower count here says nothing about improved behaviour. The prompt may still need a fresh response.

To check a cut independently, reopen its complete receipt range with the same menu, capture and sweep pin.
For example, in the [stand-in directory](#try-the-link-on-the-stand-in), keep the first prompt edit while checking the next two signed turns.

```sh
PYTHONPATH="$tools" python3 - "$job_history_pin" <<'PY'
from pathlib import Path
import sys
from loop_review import digest, encode, turns

capture = ("jobs.loop", sys.argv[1])
receipts = [p.read_bytes() for p in sorted(Path(".").glob("*.turn.loop"))]
first = turns.SignedTurns(receipts[:1])
opening = next(Path(".").glob("001-*.prompt.open"))
change = turns.block(first.turn(1), "prompt", Path("edit.txt"), opening)
menu = [None, dict(at=1, prompt=change)]
watch = first.watch(menu, jobs=capture)
for i, receipt in enumerate(receipts[1:], 1):
    watch.append(i, [receipt])
    result = watch.sweep()
    assert result == turns.SignedTurns(receipts[:i+1]).sweep(menu, jobs=capture)
    print(i+1, result["choices"][1]["lostJobs"], result["jobs"]["unlinked"], digest(encode(result)))
PY
```

The second turn links two more jobs. The third links an already unsupported reply. Both cuts show three newly affected jobs.
The fixed capture still has one legacy job with no turn. A new job or a changed worker result requires a new capture and a new comparison.

## Verify a selection

Pass one or more receipt files in review order, starting with the first turn of each session.
Interleave independent sessions as desired. This order makes no claim about simultaneity.
A missing earlier turn, including an unobserved fork, leaves the context unknown.
An adjacent attempt must name the exact previous receipt. Once a thread is bound, every resume must name it, even across gaps.
If a client reports a different thread on a failed resume, that interruption remains visible. A subsequent attempt must resume the original thread.
A session must keep the same `forkOf` value throughout. The reader refuses self-forks, circular ancestry and a parent that appears, changes or disappears in later declarations.
A parent session's own receipts can arrive in any order relative to the child or stay undisclosed.
Knowing the parent's name cannot establish the exact history the child inherited, so the child's first observed reply stays unsupported.
A filtered disclosure can reveal contradictions only among its visible records.
A missing parent's digest cannot name another known receipt anywhere in the selection, including a later turn.
Two different missing predecessors cannot share a digest.
A repeated signing key, a thread claimed by two sessions or a contradictory parent invalidates the selection before replay.
If a client fails before binding its first thread, a retry can also be numbered one.
Keep both receipts in review order. A repeated first attempt is accepted only when the preceding one in that session is incomplete and has no observed thread, and both lack a resume thread and parent.
The retry has a gap and remains blocked by the earlier interruption. Even a signed success cannot supply a historical reply on that chain.
The next attempt must name the latest first receipt. Repeated later attempt numbers still fail.
An interruption selection can hide the successful retry. The reader then checks that each such missing predecessor has a distinct possible position between the visible attempts.
It reserves the missing parent digest and reports a gap. Only the original receipts can establish what occurred there.
A change, interruption or missing context blocks later turns in that session and, where reported, that run.
The reader cannot discover other dependencies such as files shared by independent runs.

* `--pin SHA256` checks the ordered history. `--expect SHA256` checks a report including the comparison and which blocks were checked. Exchange pins through a trusted channel. Without a trusted pin an entire selection could be replaced. The report identifies each signer by the SHA-256 of its raw public key.
* `--open N prompt FILE PROOF` or `--open N reply FILE PROOF` checks an exact original block. Use UTF-8, including all whitespace in the prompt. The reply is the adapter's final result text after stripping outer whitespace. An interrupted stream offers no reply to open.
* `--at N --prompt FILE PROOF` uses the original prompt's opening with a candidate file. The signed nonce digest lets the reader reject a wrong opening even when the proposed text differs. Identical bytes preserve the request. Changing one byte requires new evidence. An earlier gap prevents editing a downstream prompt.
* `--json` includes the original commitments even where the proposal has no supported response. Only `historicalReply` can carry a reply into the comparison. `--check` requires a retained observation at every supplied turn. Exit 1 leaves the report available for inspection.

## Capture and disclosure

Observation is off by default.
With the operator's consent, set `FEATURE_LOOP_TURN_RECEIPTS=1` in the environment that starts a Codex run.
[The loop](../feature-loop.sh) gives the adapter a run reference, leg, cycle and kind for work and summary turns.
The adapter strips the settings from the client's environment.
A named run with incomplete or malformed location fields keeps its signed run identity alone.
The observer prints a diagnostic and records `launch` with just `kind` set to `run` and the `run` commitment.
A missing run or the standalone leg marker zero keeps the existing unlinked form.
A reader predating this extension rejects a run-only location.
The run still connects prompt consequences across sessions. In a job comparison the location could compete with any work cycle in that run.
The review marks those submission references ambiguous, including previously linked jobs in a growing comparison.
The outcome of the turn and the other runs' job links remain independently reviewable.
[The observer](turn_capture.py) signs a request before dispatch and signs the outcome after emitting the wrapper result.
A missing observer or write failure produces a diagnostic and leaves normal client handling in charge.
A signed start alone is unconfirmed. Other attempts might be missing entirely.

When the [native engine](../../../engine/README.md) is installed, the protocol commitment also binds the Python bridge and the embedded source fingerprint of the compiled engine.
The [recorder](../../../engine/README.md#check-a-long-turn-stream) receives projected commitments in batches.
Only the last message can retain a reply commitment. Earlier messages become activity markers before the event list leaves the recorder.
An overflow replaces the 100,000th signal with an invalid marker and removes every message commitment in the retained projection. The observer still hashes the remaining client lines.
Until close, the signed request is the only durable turn frame. A batch acknowledgement establishes no completion.
The verifier always uses its own local implementation to reproduce the signed assessment.
An interrupted observer leaves the signed start without a close and cannot change the agent result.
The observer writes private files beside the existing attempt under `agent-sessions/attempts`.
The normal restricted archive rules for run records still apply.
A `.turn.loop` file carries commitments, event kinds, timestamps, model, effort, adapter and executable information, launch and session links.
No prompt, reply, tool body, configuration text or original session ID goes into the projection.
Treat the metadata as private. Repeated identities are linkable.
The separate `.prompt.open` and `.reply.open` files hold independent random openings.
Even without the text an opening permits guessing it. Keep each private until that block is approved for disclosure.
There is no automatic export or publication.

## Scope of the signature

Each turn gets a fresh local Ed25519 key.
The [journal](exchange.py) signs canonical JSON frames with sequence, previous frame digest and time.
The [verifier](witness.py) checks the signature chain. The [same decision rule](turn_protocol.py) checks stream order, thread, outstanding tool calls, terminal event, process exit, adapter success and agreement between the last streamed message and the returned text.
Malformed, unsupported and overlong streams cannot earn completion.
Each text commitment hashes the canonical array of format, signer fingerprint, role, private random nonce and SHA-256 of the bytes.
The invocation digest covers the adapter's working directory and command arguments before the final prompt argument.
The executable digest, if present, covers the launcher file found at observation time. It may itself be a wrapper.
Within a process the observer can reuse this digest after reopening the same regular file and matching device, inode, size and nanosecond modification and change times.
It reads each prior receipt again to establish the parent link.
The stream digest includes a discarded random prefix and gives no way to reconstruct or open the raw stream.

This is a local claim about one client process.
The provider, effective settings, prior conversation, actual compacted context, project instructions, tools and workspace state remain unverified.
The manual compaction marker is a digest of the last one recorded in the binding.
A previous receipt identifies an adapter attempt. Other activity can intervene.
The signer could manufacture the entire exchange.
The reader never treats an identical prompt or a shared session as permission to reuse a different turn's reply.
