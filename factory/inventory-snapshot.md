# Rehearse one script inventory snapshot

Run from the checkout root with the local `itl`, `jj` and Git programs available.
Each invocation creates a disposable repository, ITL journal and canonical writer,
then removes them on exit. It takes no path to an existing line. There is no
scheduler, remote or worker completion hook. A local commit establishes no
checkpoint, push, GitHub date or public visibility.

## Take one snapshot

Use either invocation to commit one pair and read it back. The fixture starts with
a script, then admits one to three pages naming it. Choose the cutoff with
`--callers`. The daily example simulates the close by recording the last relayed
landing sequence then available. It never infers a day from a Git author date.

```sh
python3 -m factory.services.inventory_snapshot_lab --mode manual --callers 3
python3 -m factory.services.inventory_snapshot_lab --mode daily --callers 2
```

Both call [the same operation](../build/observability/inventory_snapshot.py). Under
`rehearsal()`, use `operation.close()` to read a verified ITL landing sequence.
Call `operation.snapshot(name, through, after=previous, mode="daily")` for the
interval after the previous close through that landing, or
`operation.snapshot(name, through)` on demand. A repeat uses the original name
and boundaries. Choose a new name and cutoff after a stale answer.

For a separate preview, `operation.preview(name, through)` records the private
request and returns the two files without submitting a commit.
`operation.admit(name, files)` checks the pair and its source again. A retry by
`operation.admit(name)` lets the canonical writer settle an interrupted ref update
and then looks for the original Git receipt before checking for movement. Recovery
after a lost reply works even if another landing has moved the line.

## What the request means

The [existing relay](../build/landing/landing_relay.py) supplies the landing events.
The rehearsal checks their continuity, recorder, facts and links against the
writer record and requires the selected commit's admission receipt. A missing
feed cannot establish an empty interval. An interval containing only this
operation's output requests no further work.

The [two private event kinds](../build/observability/inventory-snapshot.toml) are registered
only in the fixture. The request names its source landing and freezes the
repository, interval, prefix digest, writer controls, input commit and tree,
parent, view, renderer, classifier and both path digests. The parent is the
input itself. Later arrivals never change that choice.

The [writer](../build/landing/writer_outputs.py) receives the complete pair and the
selected landing as cause. Its normal admission checks and final parent
comparison apply. The additional check under the admission lock verifies the
private request, its cause, current holds, parent, message, paths and both
candidate blobs. Another parent requires explicit reselection. The outcome
records the request digest, source, submission, file digests and disposition.
Only a writer receipt supplies a line and descriptor. An unchanged pair has a
satisfied receipt and keeps the previous snapshot commit and its date.

There is no legacy `ViewPublished` entry for this operation. That shape requires
an earlier handler request. No delivery is claimed or covered. The rehearsal
uses the existing decoder for real landing, satisfaction and projection request
records in the temporary writer ledger.

## Read a snapshot offline

Inside the fixture or in a retained copy of the Git history, set `S` to a
snapshot commit. Inspect its single parent, trailers and changed paths. Only
the two inventory paths may change. Both must be regular files in the result.

```sh
git show -s --format='%P%n%(trailers:only)' "$S"
git diff --name-only "$S^" "$S"
git show "$S:verification/scripts.md"
git show "$S:verification/scripts.json"
git show "$S^:jobs/script_inventory.py" | sha256sum
```

`ITL-Input` must equal the full parent ID. For this edition the renderer and
classifier share one source file. Its SHA-256 must match both `ITL-Renderer`
and `ITL-Classifier`. Use an independently trusted copy of that edition's
[paired reader](../jobs/script_inventory.py) at the parent and compare both
byte strings. Do not execute code from the target history. The v1 JSON carries
no request metadata. Repeat at the earlier snapshot's own parent to recover it.

## Check recovery and refusals

```sh
python3 -m factory.services.inventory_snapshot_lab
```

The [exercise](../build/observability/inventory_snapshot_lab.py) also interrupts a preview
before admission, loses an answer after admission, reopens the writer and ITL
client, and competes for the same parent. It checks an incomplete feed, an empty
interval, incomplete and altered bytes, an undeclared path, a later arrival,
a held result and an independent pending delivery. It prints the local request
digests, inputs, commits, file digests and counts before cleanup.

Before real use, the owners would need to agree on who may request or refuse
a snapshot, how to attest a complete daily cutoff, which renderer editions
are trusted and retained, and how to recover private receipts across a restore
or replacement of the line. A switch would also need a reviewed boundary with
legacy deliveries, existing disclosure and release checks, and evidence for
the actual deployment. This exercise changes none of those decisions.
