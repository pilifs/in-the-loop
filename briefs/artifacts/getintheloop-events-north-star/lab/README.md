# See what the writer already does

[writer_example.py](writer_example.py) creates a disposable Git repository and uses the checkout's [commit authority](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/commit_writer.py), [SQLite ledger](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_ledger.py) and [delivery machinery](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/writer_effects.py). It runs the local receipt and projection handlers on two deliberately small input files. This is a source of legacy data for development. The ITL integration is the work to build.

## Run it

Use a trusted Linux checkout, Python 3.11+ and Git. From the repository root, after intake, run the following.

```sh
lab=briefs/artifacts/getintheloop-events-north-star/lab
python3 -ISB "$lab/writer_example.py"
```

Before intake, use the path of the extracted `getintheloop-events-north-star.artifacts/lab` directory instead. The default run removes its temporary data. To keep a sample for an import experiment, use a new directory outside the checkout.

```sh
scratch=$(mktemp -d)
python3 -ISB "$lab/writer_example.py" --keep "$scratch/example"
```

Open `events.json` and `deliveries.json` inside the new example directory. The `project/` subdirectory contains the disposable Git repository and its private writer state. The JSON files are snapshots of the existing reader's output. They do not prescribe any new ITL wire format.

## What happened?

The script records a proposed change containing a synthetic result and a test-cost input. A local evaluator supplies the changed paths and empty bindings. The writer admits the commit. The example serves only `notify` and `projections`. A second submission names the already accepted commit.

| Observable result on the reference revision | What it means |
|---|---|
| Two `SubmissionRecorded` records | Two requests reached the commit authority |
| One `CommitLanded` and one `SubmissionSatisfied` | One change landed. The second request added no deliveries. |
| One `JobReceiptObserved` | The receipt reader processed the synthetic bytes |
| One `ProjectionRequested` for `test-costs` | The writer decided that the projection needs work |
| `notify` and `projections` done, `private-transfer` and `test-costs` pending | Handler completion and the completion of subsequent work are different things |

No job, checker, cost calculation, provider, queue, remote transfer or publication runs. The synthetic receipt does not establish a Java claim. The script uses a fixture evaluator and bypasses the ordinary preparation of submission evidence in its own temporary repository. It is unsuitable for operational admission.

An instructive detail is that `SubmissionRecorded` can have a lower SQLite sequence number than `WriterInitialized`. The baseline existed before the request. Reconciliation indexed its descriptor later. Display source order accurately and use the Git descriptor chain for the history of the accepted line.

## Turn this into a first import

Read a saved snapshot from a clean, private location. Identify the edition of the source and the boundaries of the data being imported. Preserve original IDs, kinds, refs and application versions. In this example the cost request names a landing as its cause, while the receipt observation uses a receipt digest. Resolve each according to its own contract. A digest is not automatically an event ID.

Run the import twice. The ordinary history should still show two distinct requests and one landed change. Rebuild the pending-work view from the ITL history. Verify that importing the second time cannot execute pending deliveries. The delivery snapshot is a state observation, so do not reconstruct a full sequence of lease events from it.

For a larger brownfield project, borrow the read-only approach of [the initial viewer snapshot](https://github.com/pilifs/in-the-loop/blob/1ea7f9df7141655f0711d3cc5a201c9efe11da69/llm-dlc/tools/viewer_snapshot/README.md). A practical importer can inventory the available sources, preview mappings and omissions, normalize a copy, report accepted and unresolved records and resume from a known source boundary. Let new writes overlap the last imported range without double counting. Leave old records intact. Capture any choices an installation assistant would need to explain later. Building that assistant is optional.
