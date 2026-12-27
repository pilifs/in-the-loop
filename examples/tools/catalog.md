# Recover an examples catalog privately

Run this comparison from the trusted checkout. It uses the installed ITL reader, local Git objects and the running [index renderer](build.py). No collection, validation suite or proof is needed. Use a disposable Git repository with its own [landing relay](../../factory/landing/landing_relay.py) and an isolated home, state and cache. The command never creates a feed or fills a gap.

## Try the comparison

With `itl`, Git and Python with `jsonschema` available, run these short cases separately. The [comparison](../../verification/experiments/example-inventory/compare_catalog.py) builds its own temporary Git and ITL histories. It reads a few static example files from this checkout and never runs the examples.

```sh
python3 -IB verification/experiments/example-inventory/compare_catalog.py landing
python3 -IB verification/experiments/example-inventory/compare_catalog.py consumers
python3 -IB verification/experiments/example-inventory/compare_catalog.py variation
python3 -IB verification/experiments/example-inventory/compare_catalog.py failures
python3 -IB verification/experiments/example-inventory/compare_catalog.py boundaries
```

The cases exercise the command, compare all three files with `build.py --index-only` on separate copies, check search and missing rows, change the underlying data, and interrupt a render. The first case uses a late record. The others include returning to an earlier landing after later ones arrive.

## Comparison boundaries

The `boundaries` case removes pages from disposable copies. Only a constructed example with no target, result or page links to `example.json`. The other examples retain the renderer's README link, even when the page is absent. A matching link in authored prose cannot compensate for a wrong table link. This checks fidelity to the catalog, without certifying that every page exists.

During review, the original private check rejected a completed example whose page was absent. It also tried to split an empty Git listing into file fields. The comparison covers these inputs, an incorrect table link with a correct link outside the table, and a relay boundary of unknown kind.

## Choose a landing

Supply the writer's expected repository ID and the full Git object ID behind the ITL event `landing-record/RECORD`. The event must be a confirmed `CommitLanded`. The Git descriptor and the commit it admits have distinct IDs. Choose a new destination outside both repositories in a private directory.

```sh
python3 -IB examples/tools/catalog.py --repo "$REPO" --repository "$WRITER_REPOSITORY" \
    --record "$RECORD" --out "$TMPDIR/catalog"
```

The [selector](catalog_landing.py) checks one contiguous relay page through the current Git record head. For a longer history, give `--after PREVIOUS_RECORD` only for an already checked prefix. The selector rechecks that boundary and requires the selected record to follow it. The remaining page must fit the relay's 64 records and 4 MiB. It checks every observation in one ITL read, the writer repository, the accepted descriptor on the writer journal, and the exact revision and tree. Retry on a moving or incomplete feed once it has caught up.

The private copy covers numbered example folders, applications, contracts, schemas, tags, the README scaffold and shared caller fixtures. It allows 40,000 files, 800 MiB in total and 16 MiB per blob. Each listed blob must be readable in full. Relative fixture links must resolve to ordinary copied inputs. The three schemas used by the renderer must match this edition. An unrun example can lack a result. Missing evidence in a recorded bundle keeps its warning.

The [renderer](catalog_render.py) runs in a fresh isolated Python interpreter with a 45-second timeout and a 768 MiB address-space limit. Selected code stays off the import path. It discards the old index and gap page and replaces only the two ordered marker regions. Before making the directory visible, recovery compares all row IDs and paths with the tree, checks links and checks the authored bytes outside the regions.

Read the three files together with `manifest.json`. It records the selection, the SHA-256 of the ordered file names, modes and content digests after removing generated material, the running renderer edition and each output digest. Repeating a request checks the existing directory against a fresh render. A mismatch refuses the request and leaves the old directory alone. An interrupted attempt can leave temporary files outside the destination.

## Scope

This is a local comparison. [Search](find.py) still reads the committed index and tags. The [viewer](../../llm-dlc/tools/viewer_snapshot/snapshot_evidence.py) can mark an import partial. Neither reads this directory. Normal collection and [example validation](validate_example.py) still regenerate the catalog. Any later change would need to align these readers and the collector's ownership of all three files.
