# Recover a watcher notification

The [test-only warning](sharing.md) changes one recorded inbox decision.
What happens if the worker disappears at the instant it makes that notification visible?
The experiment sends the reviewed decisions through three local ZooKeeper processes to a disposable directory.
It starts no agents or live jobs and leaves the factory inbox untouched.
[Measured results](../../loops/getintheloop-north-star-results.md#one-notification-across-three-processes)

## Would revising the report repeat a notification?

The original inbox journal gives each request an audit identity within one numbered review.
Use the [local destination](shadow_inbox.py) to ask which intended actions another review would repeat.
The action in this exercise is inserting one immutable flag record into a private SQLite file.
No message is sent. This database is independent of the live inbox and the file outputs of the v1 rehearsal.

From a trusted checkout with `PYTHONPATH=llm-dlc/tools`, supply a signed package, its separately obtained publisher fingerprint
and openings for every supported notification. Use a new database in a private directory.

```python
from loop_review import shadow_inbox

review = shadow_inbox.opened(package, openings, publisher=publisher_pin,
                             destination="team/assembly-review", batch=16)
store = shadow_inbox.Inbox.create(path)
preview = store.inspect(review)
print(preview["counts"], preview["excluded"])
```

The original job and attempt identify an occurrence, even when positions or signed commitments change.
Use a stable destination name scoped to the originating factory and recipient.
The key commits to the operation, destination, occurrence and intended version, initially 1.
The observed notification digest, original flag and proposed flag must also match the reserved request.
`bind` accepts caller-supplied occurrence mappings for controlled fixtures. Such mappings have no source authentication.

To run the local exercise, give one writer a generation for that exact plan.
Each step commits at most one issue, group of destination rows or acknowledgement.
A missing reply calls for a new inspection of the same file.

```python
generation = store.grant(review, expected=preview["generation"])
while store.step(review, generation) != "complete":
    pass

store = shadow_inbox.Inbox(path)
other = shadow_inbox.opened(package, openings, publisher=publisher_pin,
                            destination=review.destination, batch=64, proposal=peer_receipt)
result = store.inspect(other)
print(result["counts"], result["visible"], result["acknowledged"])
for row in result["rows"]:
    if row["status"] in ("conflict", "superseded"):
        print(row["job"], row["key"], row["status"])
```

* `counts` compares the entire proposal. A recorded action can match before its new batch is issued.
  `visible` counts only exact matches in the issued prefix. Acknowledgement requires every pending row.
* `reserved` means an earlier issue already bound that payload. `absent` has no such reservation.
  A conflicting request at the same version or an unrecorded older version blocks the writer.
  For an intentionally new action pass `versions={occurrence: 2}` to `opened`, substituting the intended higher version.
  Obtain the occurrence from the corresponding `action.occurrence` in `other.rows`, whose entries are `(job, audit, action)`.
  Keep the same version on every retry. Changing versions solely to clear a conflict can duplicate an action.
* A supervisor can grant a new generation using the last observed generation as `expected`.
  This fences the previous writer even on an identical retry. A generation coordinates cooperating writers. It provides no authentication.
* The database must stay intact and trusted. This small rehearsal rechecks the plan journal on every step.
  It does not cover database rollback, separate hosts or external effects outside the transaction.

[Reproduction and controls](../../loops/getintheloop-causal-graph-north-star-results.md#does-a-revised-report-repeat-an-action)

## Simulate worker interruptions

Use the [compiled engine](../../../engine/README.md#use-the-engine-from-python) in a trusted checkout.
Start with 81 generated requests. The final batch has only one member.

```sh
tool=llm-dlc/tools/loop.py
ITL_ENGINE=rust python3 "$tool" simulate --failures --seed 42 --runs 500 \
  --expect 9c9931508f81724140903a14ede25fe47f7a0bf1850bdc74797361fd05809b8b
```

To check an actual policy change, start with the signed `package`, independently obtained publisher fingerprint `pin` and optional narrowed `review` from [the exchange](sharing.md#try-a-fork-offline).
Omit `--receipt` to use the signed proposal itself.
Use new paths outside the checkout. Keep both files private and keep the simulation report with them.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/simulation.XXXXXXXX")
ITL_ENGINE=rust python3 "$tool" simulate --failures --seed 42 --runs 500 --batch 16 \
  --inbox "$package" --publisher "$pin" --receipt "$review" \
  --save-cut "$out/before.json" --out "$out/recovered.json"
```

The first trial stops immediately after making the first changed flag visible, or the middle supported item if no flag changed.
Later trials select batches and subsets of visible outputs from the seed. A later file can be present while an earlier file is absent.
Both the request and its acknowledgement encounter a write that never happened or a lost reply.
The simulated worker restarts with a private inventory and fills only holes in an idempotent sink.
An independent branch checks each duplicate event. A deliberately conflicting output must stop reconciliation.
All recovered decisions, effect identities and journal bytes must match the uninterrupted control.

The unsigned 64-bit seed and trial count reproduce the schedule independent of CPU count.
Use `--json` for the per-batch interruption counts and both journal pins. Use `--expect` with the simulation digest to repeat the complete comparison.
The experiment accepts 1 to 4,096 trials and widths 1 to 64, up to one million requests across trials and 16 million request and batch pairs.
The [engine](../../../engine/src/delivery/experiment.rs) uses up to four independent lanes and never writes a notification.
The control is fully replayed before trials start.
The single-batch experiment restores its earlier checkpoint and reconstructs the earlier outputs from the immutable plan.
It checks the two changed frames, outstanding requests, state and complete directory at acknowledgement before sharing the rest of the control.
The two exports are v1 shadow journals. Their bytes carry no attestation of actual delivery or cluster behaviour.
The ordinary reader can verify them as below. A new import uses fresh commitments so its pins will differ.

### Interrupt the replacement too

Add `--every-batch` to carry the same simulated journal and output directory through repeated failures.
Try the generated control with a seed and digest first.

```sh
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py simulate --failures --every-batch \
  --seed 42 --runs 500 --expect aec7ced75c694076a2145f2a97275822078883f692d794d4fd7b1ccd94540d53
```

Every trial starts before the first delivery. Every batch encounters both write faults and two worker exits.
The first worker leaves an arbitrary subset of the requested files visible.
Its replacement checks every file, restores the earliest missing one if there is one and exits before acknowledgement.
The next worker checks the directory again. It must find exactly the remaining holes under the original request IDs.
It fills those holes and submits the acknowledgement. The next batch starts from this trial’s own [checkpoint](../../../engine/README.md#interrupt-a-continuation).

A v3 report counts files restored by the first replacement in `repairs.restored`, files still missing in `repairs.remaining` and batches with no work left for the second replacement in `repairs.complete`.
The first two counts must sum to `counts.missing`. The report binds the same external journal digest when supplied.
The exported cut is still the first trial at the selected notification, before either replacement acts on that batch.

For reproducibility the engine draws unsigned 64-bit values from SplitMix64 in trial order.
In this mode it visits batches in order. The selected batch in the first trial uses the fixed visible prefix through the selected notification.
For every other batch it draws one mask, low bit first. It then draws once for each write, issue before acknowledgement, including in the fixed batch.
An odd draw means the write was absent. An even one means the response was lost.
[Results for the signed inbox](../../loops/getintheloop-north-star-2-results.md#what-if-the-replacement-worker-also-disappears)

## Read a recovery offline

Start with the package, publisher fingerprint and narrowed review from [the exchange](sharing.md#try-a-fork-offline).
Use a trusted [standalone reader](README.md#share-and-verify) built with this version of the tool.
The two journals must belong to that exact package and proposal.
Set `end` to the SHA-256 printed for the recovered journal, obtained separately.

```sh
python3 -I reader.pyz verify test.loop narrowed.json --publisher "$pin" \
  --inbox-journal recovered.json --expect-journal "$end" \
  --from-journal before.json --html review.html
```

Open **Inbox changes** to inspect job 003296.
**Written at interruption** selects the pending batch's visible files.
**Unwritten at interruption** selects its remaining requests.
The counts refer to the supplied snapshots.
The reader checks that every earlier event survives at its original position and that every visible output survives with the same bytes by digest.
Use `--job job-003296` to inspect one record or `--open FILE` to include its [opening](sharing.md#open-one-record-and-return-the-change-to-the-author).

Verify `before.json` on its own with `--inbox-journal before.json --expect-journal "$cut"`, using the interruption's digest.
A valid incomplete journal reports its outstanding work and returns 1.
An invalid journal fails validation.
Use both digest pins individually when relying on a specific interruption.
The end digest alone permits other valid prefixes.

## Exercise the cluster

This optional host experiment uses a previously prepared, pinned toolchain.
Only the host launcher needs those tools. The simulation and offline reader run without them.
[Comparison with simulated recovery](../../loops/getintheloop-north-star-2-results.md#did-the-simulation-predict-the-recovery)

On the factory host, use Python 3.11 or later with cryptography 40 or later, Linux with Bubblewrap, and the [prepared dependencies](../../../verification/readiness/receipts/5d279b19f783d1296038e709b3d7497752cd7d381b8b2a4231eb595098fc2489.json).
The launcher checks the JDK 17 tree and the selected ZooKeeper 3.8.4 classpath against that receipt.
Use `--jdk DIR` and `--bundle DIR` to point to the same inputs elsewhere.
Both commands use new directories in a private network namespace.
Each member has its own data directory.
Keep the journals private.

From the repository root, set `package` and `review` to the two input paths and `pin` to the publisher fingerprint.
Use fresh output paths.

```sh
tool=llm-dlc/tools/loop.py
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
out=$(mktemp -d "$TMPDIR/recovery.XXXXXXXX")
systemd-run --user --scope -q -p MemoryMax=900M -p MemorySwapMax=0 timeout 55 \
  python3 "$tool" rehearse-inbox "$package" "$review" --publisher "$pin" \
  --batch 16 --save-cut "$out/before.json" --out "$out/recovered.json" \
  --save-repair "$out/repair.json" --save-engine "$out/delivery.itl"
```

The [driver](quorum/driver.py) picks the first changed flag in job ID order or the middle supported observation if none changed.
It exercises these boundaries.

1. Interrupt two supervisors during [writer handoff](#hand-off-a-writer). Reject both older writers at the same position. Pause both followers. Wait for the new writer's proposal to appear in the leader's transaction log, kill the leader, discard both follower processes and restart those two from disk. The interrupted caller must report uncertainty. The prior prefix must be intact. The isolated proposal must be absent.
2. Restore the third peer. Send the same request and leave the submitter's reply unread. A different peer must now report the committed request through a write fence. Kill the leader. The next leader must retain it, recognize an identical retry and reject different bytes at the same position.
3. Exit the worker on either side of the selected file's hard link inside [immutable publication](../../../jobs/immutable.py). The second exit leaves the file visible, with acknowledgement outstanding. Stop a replacement after its first new link, or before acknowledgement if everything was visible. Reconcile the directory in another fresh process. Only missing outputs may be created. Sync the directory even when the last link was already visible. A different digest at an existing name stops recovery.
4. Kill the remaining follower. Wait for the acknowledgement bytes in the lone leader's log. The client must receive no success. Restore a majority, read the committed prefix again and check whether that exact acknowledgement made it. If absent, confirm the existing files before acknowledging them.
5. Finish the remaining deliveries, kill all three peers and restart from disk. Read back the complete journal through each peer and compare it with the output directory.

### Compare a repair with the simulation

The new rehearsal always interrupts the replacement. Use `--save-repair` to keep that intermediate packet.
It has the same events and head as `before.json`. Its inventory adds the earliest missing output, if any.
Both replacements recover from the same independently pinned checkpoint and read the output directory for themselves.

Repeat the experiment on the exact peer journal using the same package, proposal and width.
Use the variables from the rehearsal above. The following comparisons include the trailing line feed.

```sh
ITL_ENGINE=rust python3 "$tool" simulate --failures --every-batch --seed 42 --runs 500 --batch 16 \
  --inbox "$package" --publisher "$pin" --receipt "$review" --engine-journal "$out/delivery.itl" \
  --save-cut "$out/predicted-before.json" --save-repair "$out/predicted-repair.json" \
  --out "$out/predicted-end.json"
cmp "$out/before.json" "$out/predicted-before.json"
cmp "$out/repair.json" "$out/predicted-repair.json"
cmp "$out/recovered.json" "$out/predicted-end.json"
```

Use the printed **First repair journal** digest independently with `verify --expect-journal`.
The v3 simulation digest covers the schedule and summary. It retains its original encoding.
Verify the repair against `--from-journal before.json`, then the completion against `--from-journal repair.json`.
The repair is still incomplete and returns 1 even when the whole outstanding batch is visible.
To [restore on new peers](#restore-on-fresh-peers), supply `repair.json` and its digest instead of the original cut.
A restore uses the supplied interruption. Only a new rehearsal can export another first repair.

In a checkout with the compiled engine, `outbox.interruptions(report, seed, runs, batch)` returns the summary, selected interruption, repair and completed packet.
The older `outbox.simulate` returns its usual three values, including in repeated mode with `every_batch=True`.
[Measured peer comparison](../../loops/getintheloop-north-star-2-results.md#can-a-teammate-recover-between-the-two-worker-exits)

## Hand off a writer

An old writer can know the correct predecessor even after its replacement has taken over.
The [peer adapter](quorum/Journal.java) therefore checks two versions in the same append transaction.
The version of `/journal` counts records. The version of `/writer` counts ownership grants.
Changing ownership never changes the recorded history or an effect ID.

The [supervisor](quorum/ownership.py) keeps a single [ownership record](../../../engine/README.md#recover-writer-ownership) in a private directory inside the rehearsal.
Each new grant runs in a fresh interpreter. Its connection starts without permission to append.
The supervisor locks the directory, checks the peer's generation and stamp against the saved record and saves the proposed transfer before requesting it.
It syncs the file before each rename and the directory after each rename.
The peer checks the previous stamp at the specified version and advances that version conditionally.
Only a new successful write grants ownership. A reader or a previous writer cannot ask for another grant on its connection.

The [driver](quorum/driver.py) leaves the connections alive across two supervisor exits.

1. Stop after saving the intended grant but before sending it. Confirm the peer still has the prior stamp.
2. Retry the exact proposal from disk, then exit after sending it and before reading the reply. The test harness alone reads the reply. Verify that an identical delayed proposal loses and that the wrong stamp at the current version cannot win.
3. Start a third supervisor on a new connection. It has to recognize the lost reply and win the following generation. Recover the journal and sink inventory on this connection and reconstruct the same next issue. Both old writers must fail to append it even after reading the current head.

The report gives the unacknowledged and replacement generations in `lostGeneration` and `replacementGeneration`.
`supervisorMs` covers opening the replacement connection, recovering ownership and recreating the proposal.
`fencedWriterAt` counts records at the contested append. `writerGeneration` gives the final grant after the cold restart.
A delayed registration and a different header must still fail after restarting every peer.

This covers a cooperative supervisor in an isolated namespace with an intact local directory.
Provisioning a new store is explicit. A missing or damaged record, an unknown owner, a rejected swap or an unavailable majority stops the handoff.
The script never installs a new owner from the peer's word alone. On an uncertain reply a replacement must start over with the saved record.
Ownership records stay inside the rehearsal. A delivery packet carries no evidence of which connection wrote it.
[Measured results](../../loops/getintheloop-north-star-2-results.md#can-an-interrupted-supervisor-leave-two-writers)

## Restart from an outstanding issue

The rehearsal checkpoints the committed issue before interrupting the worker.
A fresh interpreter receives the checkpoint digest from the driver. It reads the checkpoint from disk, opens a new peer connection and checks the committed boundary and current output directory before publishing any missing files.
The driver keeps the writer idle during this repair. Any later position stops the replacement.
After resolving the uncertain acknowledgement the driver discards the writer and opens a new one from the same issue and exactly one successor record.
It compares the entire new checkpoint with the one made before discarding the writer.

The local checkpoint starts with the compact JSON array
`["itl-delivery-checkpoint/v1",{"next":count,"sha256":frame},payload,{"index_offset":offset,"sha256":index}]`
followed by one LF and the [pending snapshot](../../../engine/README.md#recover-pending-effects).
Here `frame` is the whole-frame digest and `payload` is the engine digest at the same cut.
The index offset is relative to the start of the snapshot. The independent SHA-256 covers the entire file.
A trusted checkpoint vouches for prior state. It cannot authenticate a skipped record that has since been damaged.
The final peer audits still start at registration and compare every byte with independent replay.

The [script](quorum/partition.py) accepts a synchronous transport and a fresh inventory function.
Only use an independently retained checkpoint pin and a store that verifies the registration and predecessor at the requested position.

```python
state = Partition.restart(plan, connection.stream, inventory,
                          checkpoint=path.read_bytes(), pin=trusted_sha256)
missing = state.missing(inventory())
```

The transport calls `accept(frame)` for each complete child and returns the fenced count and whole-frame digest only after a complete read.
The Rust implementation streams those records through [Recovery](../../../engine/README.md#restart-a-conditional-writer-from-a-record-stream).
The Python reference rebuilds the earlier checkpoint from the plan and checks it byte for byte before admitting further records.
Neither path issues a request during recovery. The script rejects a checkpoint while an append remains unresolved.

## Check the replicated frames

`--save-engine` writes a private binary journal. Each peer stores the digest of its header at position zero.
The export reconstructs that header from the numbered plan and appends the original bytes read from the peers.
The header names the reproduced review digest, revision `delivery/v1`, one slot, the batch width and every ordered pair of effect ID and expected file digest.
No notification text is needed. The signed import does not attest to these deliveries.

Give a teammate the same signed package, proposal, two JSON packets and this file.
Use the separately obtained publisher fingerprint and the printed **Recovered journal** digest as `end`.
The [standalone reader](README.md#share-and-verify) checks every frame, including the final byte boundary.
It needs access to the installed cryptography package. Use `-I` only if that package is available in isolated mode.

```sh
python3 reader.pyz verify "$package" "$review" --publisher "$pin" \
  --inbox-journal "$out/recovered.json" --expect-journal "$end" \
  --from-journal "$out/before.json" --engine-journal "$out/delivery.itl"
```

In a checkout with the compiled engine, run the failure simulation against those same bytes.

```sh
ITL_ENGINE=rust python3 "$tool" simulate --failures --seed 42 --runs 500 --batch 16 \
  --inbox "$package" --publisher "$pin" --receipt "$review" \
  --engine-journal "$out/delivery.itl"
```

A complete local control must reproduce the supplied journal before the first trial.
Every interrupted trial must then recover the control's journal bytes, decisions and effect identities.
This version 2 report binds the file digest and the final engine head. The ordinary version 1 experiment keeps its original simulation identity.
Only the simulation's in-memory worker is interrupted. There is no connection to the peers or to the original inbox.

## Restore on fresh peers

Set `cut` to the printed interrupted journal digest.
The old peers and output directory are gone.
This restores the logical journal and the visible files from the package, proposal and interruption alone.
The files contain only the deterministic numbered decisions, which makes it possible to reconstruct their bytes and check their digests.
A real external action needs its own acknowledgement or reconciliation.

```sh
systemd-run --user --scope -q -p MemoryMax=900M -p MemorySwapMax=0 timeout 55 \
  python3 "$tool" rehearse-inbox "$package" "$review" --publisher "$pin" \
  --recover "$out/before.json" --expect-journal "$cut" --out "$out/restored.json" \
  --save-engine "$out/restored.itl"
cmp "$out/restored.json" "$out/recovered.json"
cmp "$out/restored.itl" "$out/delivery.itl"
```

## What the reader checks

The [inbox adapter](outbox.py) takes only supported decisions from the verified report.
In a checkout with the compiled bridge, the [Rust delivery rule](../../../engine/src/delivery.rs) checks request order, acknowledgements and output commitments.
The [prepared sequence](../../../engine/README.md#verify-several-cuts-of-one-delivery) binds each event to its exact canonical bytes and position.
The launcher and the two-packet comparison each prepare the review once. They check every supplied prefix independently before comparing the visible files.
Set `ITL_ENGINE=rust` before the rehearsal to require the compiled driver. The launcher mounts the trusted bridge and its build fingerprint inputs read-only.
The driver checks the build again inside the private namespace and reports the engine used.
The standalone reader uses the Python reference. The driver also uses it for a separate full replay after restart.
Use `ITL_ENGINE=python` to exercise the reference throughout.
Both distinguish a pending request from an output that is visible and still awaiting acknowledgement.
Missing notifications and open comparisons never become deliveries.
Requests are ordered by numbered job ID, independently of actual dispatch times.
The [compiled exporter](../../../engine/bridge/src/replica.rs) reproduces the successful prefix before translating the engine events into a numbered packet.
It compares the remote and payload commitments, absolute byte count, outstanding effect identities and current inventory.
The isolated experiment checks the actual peer frames separately with the Python encoder.
The [adapter](quorum/Journal.java) commits one [engine frame](../../../engine/README.md#commit-a-batch-to-an-external-store) per ZooKeeper transaction.
Each frame after the header holds one issue or acknowledgement. The engine checks its previous payload digest, offset, decision, effects and resulting state.
ZooKeeper stores SHA-256 of each **whole frame** as the transport head. The frame itself ends in SHA-256 of the **payload**.
The conditional operation checks the predecessor and atomically updates the head digest at the expected version alongside the new immutable child.
Each connection checks the same initial header digest. An identical child at position one with a different initial digest is a conflict.
A separate write on the reading connection fences each read.
The [driver](quorum/partition.py) can continue from its last verified position. The peer checks that position even for an empty suffix.
The writer checks the exact attempted bytes, final head and observed inventory before advancing on a lost reply.
An empty suffix can race the first write. A retry sends only the same proposal and checks a new fenced read even when the store reports a duplicate.
The counters `fencedReads`, `suffixRecords` and `prefixRecordsSkipped` cover these successful reconnects, excluding cold reads and deliberate refusals.
Each full audit checks the entire sequence and every visible file. Old logical backup packets retain their v1 format.
The experiment always creates fresh ZooKeeper namespaces.
Only a committed request may publish.
Every batch needs a digest for each file before its acknowledgement can advance the journal.

The format `factory-inbox-journal/v1` uses the [canonical encoding](sharing.md#what-is-bound).
The initial head hashes the array of schema, reproduced report digest and maximum batch size.
Each one-based event binds the previous head and the next requests or their acknowledgement map.
The new head hashes the event.
Each effect ID hashes the array of schema, report digest, numbered job ID and its signed commitment.
This ID survives changes to batching.
Each output hashes the canonical request **with** its final LF.
The packet and event digests exclude the LF.

The verifier checks the complete prefix and reported output inventory against the proposal.
The signed import authenticates neither the experiment nor the resulting journal.
The rehearsal uses three processes on one machine with shared hardware and a local filesystem.
It supplies no evidence of a production deployment, independent backup custody, power-loss safety or a person reading the report.
