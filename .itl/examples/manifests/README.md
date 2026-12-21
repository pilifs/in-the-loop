# Do the core and bridge still declare the same dependencies?

Copy this directory as `.itl` in a disposable Git project. With the installed
`itl` and Python 3.11+, compare the two crates at two recorded revisions.
Use fresh answer names each time. Keep the printed pins separately.

```sh
itl ask crates/dependencies --input early --save early
itl ask crates/dependencies --save late
itl questions compare early late --case serde
```

For each of three names, the [question](projects/crates/questions/dependencies.json)
checks the crates' direct `[dependencies]` tables. At the earlier revision, both
crates required `serde` and `serde_json`. The later core makes both optional.
The bridge still requires both. The core has no entry for itself, so
`core/itl-engine` reads `not-declared` on both inventories. An unavailable
manifest would leave the comparison unresolved.

## Could an unchanged disagreement still merit review?

```sh
itl ask crates/dependencies --measure features --input early --save early-features
itl ask crates/dependencies --measure features --save late-features
itl questions compare early-features late-features --case serde_json
itl questions compare early early-features
itl questions compare late late-features
itl ask global/trace --project crates --id bridge/serde_json
itl questions verify early --show
```

Try `itl questions compare early late-features --cross --case serde`.
Both saved comparisons agree on this dependency. Reuse the early requirement
question on the later manifest and the two crates disagree. The feature
question still finds agreement. The separate list of changed measurements
also identifies `serde_json` even though both feature comparisons disagree.

The alternative compares the default feature setting and sorted explicit
feature names. Both revisions show the same two disagreements, `itl-engine`
and `serde_json`. The later bridge newly requests `raw_value` for `serde_json`.
The core requests `float_roundtrip` throughout. Review the changed request
even if your review queue normally looks only at new disagreements.

These are declarations. Optional dependencies can still be enabled through
features. The projections cannot establish which features a build selected,
which versions were resolved or whether the change is compatible.

## Check against the originals

The portable walkthrough uses only the [two pinned inventories](project.toml).
For a separate check run the following from the full trusted in-the-loop checkout
with both Git revisions present. This explicitly runs [check.py](check.py).
It reads the four [pinned blobs](source-pins.json), checks the source tables
and both projections, tests missing bridge evidence in memory, then restores it.

```sh
modules=$(mktemp -d "$HOME/.cache/manifest-reader.XXXXXXXX")
itl python --inference "$modules"
itl python --questions "$modules"
python3 -I -S -B .itl/examples/manifests/check.py "$PWD" "$modules"
```
