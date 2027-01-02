# Recover a private campaign after losing the checkout

This [rehearsal](../build/orchestration/campaigns/campaign_restore_lab.py) runs only on invented participants,
a disposable Work journal and a disposable Git repository. It accepts no checkout,
journal, store or service address. It requires the existing ITL, jj and Git clients.
From the source checkout root, run the following command.

```sh
python3 -m factory.services.campaign_restore_lab
```

The command prints counts and removes its temporary files. It creates no live
campaign, writer authority, message or transfer. The ordinary writer backup and
restore still cover their own namespace. The [results](../llm-dlc/loops/campaign-restore-results.md)
give the measurements and negative controls.

## What the copy contains

The [reader](../build/orchestration/campaigns/campaign_restore.py) takes one Work answer for the ordered
events, journal head, control state and the four membership, branch, queue and
integration pointers. It reads the [private refs](campaigns.md#work-on-a-private-head),
including the workspace reservation blob, every retained pin and the trial inputs
and candidates. Only these object roots enter a self-contained Git pack.
A parent revision can therefore survive without its ordinary branch name.

The copy also needs the exact handoff and review bytes in the private Pairs store,
the [integration documents](campaign-integration.md) by digest, and a separate
observation of pending advances and unfinished workspaces. The source readers
must agree with the reconstructed membership, branch, queue and CAM-05 history.
After packing, the reader compares the refs, private material and journal cut again.
A change during capture requires a fresh copy.

Keep the latest successful SHA-256 pin separately from the copy. A newer hold
invalidates an earlier copy for that newer boundary. The example keeps the pin
in the caller. If both the copy and the independent record of the latest cut
are lost, the reader cannot discover later holds or prove freshness.

## What comes back

The source workshop exits before the backup is opened. The destination uses a fresh
home and cache settings and a new bare Git repository without remotes or object
alternates. The [inventory check](../build/orchestration/campaigns/campaign_restore_read.py) follows the
recorded assignments, both reports, verdicts, required checks, receipts, failed
trial and pending correction. Git checks the exact object set, sizes, trial parents
and refs. Any required ref, object, event or evidence file missing from the copy
stops the restore before a result is offered. There is no fallback to the line.

The recovered files are an inert journal prefix, the private evidence, an inventory
and the repository. The prior actors and workspace reservations remain evidence.
No signing keys, active sessions, dispatch permissions or runnable journal are
installed. Effects stay paused. A [lost reply](../build/orchestration/campaigns/rules/campaign_restore.py) can
identify an existing advance by its trial ID. An uncertain write with no receipt
still needs reconciliation with the authority that could have recorded it.
Neither answer allows a resend.

## Limits

- This one-campaign example covers child trials and the first private acceptance.
  Unsupported integration actions or journal kinds stop the rehearsal. It does
  not recover a canonical submission, a dispatcher or a running queue.
- The fixture records synthetic check results and synthetic decision references.
  `referenceOnly` lists digests without a separate protected payload here.
  Check executables, raw logs and external stores are outside the demonstration.
  Workspace contents outside the empty starting trees are listed as exclusions.
- The reader limits a cut to 500 events and 512 Git objects. It allows 2 MiB each
  for the journal, uncompressed Git content and evidence, a 4 MiB Git pack and
  8 MiB each for the serialized copy and restored files. `peakFileBytes` counts
  the copy and restored regular files while both coexist. It excludes the source,
  temporary Git internals, memory and filesystem overhead.
- Operational use would need an approved private storage boundary, independent
  custody of the latest cut, coverage of missing sources, and a separate decision
  about re-establishing ownership and reconciling effects. Nothing here enables it.
