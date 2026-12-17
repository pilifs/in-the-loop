# Initial viewer snapshot

Run `python3 llm-dlc/tools/viewer_snapshot` from the factory checkout. The importer reads Git
objects, watcher files and the writer's read-only ledger. It never starts a run, asks for a
checkpoint, uploads a log, acknowledges a delivery or opens an exporter outbox for writing.
[The continuous exporter](../../viewer-export.md) owns both sequence numbers and delivery.

The private audit records [submitting turns](../../../jobs/README.md#which-turn-submitted-a-job) under `details.jobs.submissionTurns`, keyed by job ID when present.
Each entry holds the leg, cycle and a session digest, or null for an unknown session.
The digest covers the viewer's canonical JSON for `["job-session/v1", session]`.
These details stay out of the public job rows.

## Protected rehearsal

A repository under the publication guard requires a new private cut at the verified public
boundary. Capture binds the release generation, projected commit and private writer cursor.
The current display can advance on clearance while the verified public Git pin stays fixed.
Only a current selection can build or verify. The exporter's signed handoff rechecks the
seed against the approved inventory before assigning public sequence numbers.

Runtime records require an approved projection. A live watcher file cannot provide ownership.
Supplying a watcher root enables trace custody checks. The protected cut never samples live
queue records or private landing files directly. Public totals cover authorized inputs only.
See the [rehearsal limits and recovery procedure](../../viewer-export.md#disclosure-rehearsal).

## Take a private cut

Use the actual integration checkout for the watcher. Let the factory supply its configured
archive and trace roots. Each independent history gets a fresh epoch. A full local Git object
database is needed even when the working copy is on a different revision.

```bash
export TMPDIR="$HOME/.cache/in-the-loop/snapshot-tmp"
mkdir -p -m 700 "$TMPDIR"
tool=llm-dlc/tools/viewer_snapshot
epoch=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
out="$HOME/.local/share/in-the-loop/viewer-snapshots/$epoch"
pin=$(git rev-parse refs/remotes/origin/develop)
python3 "$tool" capture --out "$out" --rev "$pin" --epoch "$epoch" \
    --schema in-the-loop@2 --watcher-root "$HOME/code/in-the-loop"
python3 "$tool" inventory --out "$out"
python3 "$tool" build --out "$out"
python3 "$tool" verify --out "$out"
```

The local tracking ref is a candidate. The latest confirmed develop transition, the exact
checkpoint receipt and ancestry on the writer line must agree. The importer records the
repository, baseline, journal and last event **before** sampling mutable files. It records a
separate observation time, complete byte boundaries, outstanding deliveries and the line used
for journal replay. New events after the lower bound belong to the exporter. Runtime observations
newer than the public pin are reported separately. Proof evidence always comes from the pin.

The output root must be private and outside both repositories and outboxes. Keep it on local
storage. `capture/` contains the private queue and complete landing lines. `inventory/` contains
a grouped inventory, excluded inputs with reasons, the evidence index by key and the normalized
baseline. `build/migration.json` describes the direct route. Only `build/seed/seed.json` and
`build/seed/rows.ndjson` enter the exporter. The ID is the SHA-256 of the exact descriptor bytes.

Each step verifies its inputs and installs an entire directory by rename. Repeat an interrupted
command with the same output root and arguments. Finished stages are immutable. Use a new
directory and epoch if the pin, input digests, readers or writer identity changed. A failed
sample leaves no completed capture. Take another cut if the queue moved, the journal diverged
or a publication decision changed. Re-run `verify` immediately before handoff. It reads current
publication decisions and fences again. Never hand off an older verification after a withdrawal.

An incomplete or unanchored seed stays in shadow mode. Read `inventory/inventory.json` for
`coverage`, `gaps`, `hostGaps` and `details`. A null job status has no collected receipt.
A failed prerequisite is reported separately. The finding audit distinguishes historical
classifications from confirmed external report groups and counts suppressed rows separately.
The optional public assessment defaults off. Use [the same mode](../../viewer-export.md#finding-assessments)
for every stage after capture, including independent migration and verification. Each decision
uses evidence from the selected tree and the captured public session state.
The usage audit reconciles daily totals with the rollup and gives the difference
after rounding estimated model and effort shares. Never use a missing scope to infer deletion.

## Replay the December 9 discrepancy

The offline path has no writer cursor, public session URLs or synthetic watcher queue.
The first inventory command also takes the offline cut. The viewer checkout supplies test
data through immutable Git objects at `988962cec84ee1e6f257e61adf52b981de3b2f64`. The fixture
reader verifies the v1 manifest, schema and records segments and excludes the live lane.
It refuses an anchored run or a different source revision.

```bash
epoch=$(python3 -c 'import secrets; print(secrets.token_hex(16))')
out="$HOME/.local/share/in-the-loop/viewer-snapshots/$epoch"
python3 "$tool" inventory --out "$out" --epoch "$epoch" --rev 4e07bdb48ec36416bc41059f9f892f837b4b41a0
python3 "$tool" build --out "$out"
python3 "$tool" compare --out "$out" --fixture "$HOME/code/viewer-in-the-loop"
python3 "$tool" migrate --out "$out"
python3 "$tool" verify --out "$out"
```

`compare/comparison.json` reconciles original key collisions, statuses and copy. The proposed
copy file in that directory keeps draft flags and bracketed placeholders. It is for editorial
review only. The 264 legacy landing rows lack the continuation evidence needed to infer outcomes.
Use the watcher's complete logs and `landing_timing.read` for the authoritative fold.

## Upgrade and roll back

The direct build reads the keyed inventory. The other route freezes the previous representation
and independently re-reads the pinned evidence and capture to prepare field-level backfills.
Both routes share the current decoders. The upgrade checks the evidence references, applies
the mapping, checks recovered statuses against the receipt join and compares sorted values
and exact seed bytes. Missing sidecars require source backfill. Old transport sequences and
envelope times never enter the logical comparison.

For another epoch use `compare --out "$out" --previous /path/to/previous/build/seed`,
then `migrate` and `verify`. An optional `--aliases FILE` contains reviewed JSON mappings,
for example `[{"type":"brief","old":"one","new":["two","three"],"reason":"split by scope"}]`.
Several old keys can name the same new one. Every target must have its own evidence. Read
`compare/mapping.json` for changed and dropped fields, causes, aliases, withheld and retired
keys. New incompatible schemas need a new decoder and compatible readers before use.

Keep both generations and receipts. Reconcile both to an agreed public checkpoint and account
for later runtime events before requesting a viewer pointer switch. For rollback, verify the
prior compatible generation against current withdrawals, backfill any new restrictions and
reconcile forward before selecting it. The importer performs no switch or historical rewrite.
