# Do both consumers request the same features?

Storage and the command line use three of the same dependencies today.
They disagree about the features to request for one of them.
The previous comparison asked about the core and bridge. Reuse the
measure and roster, then change which two crates you compare.

## Try the reader's patch first

Copy this directory as `.itl` at the root of a disposable Git project.
With the installed binary, Git and Python 3.11+, run these from that root.
The [proposed patch](clients.patch) adds one declaration.

```sh
git apply --check .itl/clients.patch
git apply .itl/clients.patch
itl questions list
itl ask clients/dependencies --input early --save earlier
itl ask clients/dependencies --save later
itl questions compare earlier later --case itl-engine
itl questions compare earlier later --case serde_json
itl ask clients/dependencies --measure requirement
```

| Direct dependency | Earlier feature settings | Later feature settings |
| --- | --- | --- |
| `itl-engine` | Both disable defaults and request `journal` | Only the CLI adds `graph` |
| `serde` | Only storage declares it | Both request `derive` |
| `serde_json` | Only storage declares it as an ordinary dependency | Both use the default settings |

All three cases reverse agreement. Switching to the requirement measure
on today's evidence makes all three match. If you're reviewing which
components request `graph`, keep the feature comparison.

A missing declaration in a checked `[dependencies]` table reads
`not-declared`. In particular the earlier CLI **did** name `serde_json`
under `[dev-dependencies]`. An unavailable observation would leave that
comparison unresolved. The [two projections](project.toml) cover only
these three names. Neither comparison establishes the features Cargo
actually enabled, the reason for a change or whether it was safe.

## Make the same transfer from a saved answer

Start again in two fresh directories. Run this setup from the source
checkout root with the installed `itl` on PATH.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/consumers.XXXXXXXX")
git init -q "$work/sender"
git init -q "$work/receiver"
cp -R .itl/examples/manifests "$work/sender/.itl"
cp -R .itl/examples/consumers "$work/receiver/.itl"
cd "$work/sender"
itl ask crates/dependencies --measure features --input early --save launch
itl questions private
itl questions inspect
```

Keep the printed answer pin independently. Identify the directory labeled
`answers` by `inspect`. For this exercise both projects may use the
public sample and that one answer. Set `answers` to the directory and
`expected` to the retained answer pin. Stay in the same shell.

```sh
cd "$work/receiver"
itl questions resume --file "$answers/launch.json" --pin "$expected" \
  --inventory "$work/sender/.itl/projects/crates/fixtures/early.jsonl" \
  --as clients/dependencies --draft imported
itl ask clients/dependencies --draft imported
```

All three cases are unresolved. The old arms are `core` and `bridge`.
The new observations have `manifest` values `local` and `cli`. In the
printed private file change `question.arms` to `["local", "cli"]`,
`compare` to `[["local", "cli"]]` and update the title. Review the proposed
change alongside [the reader's version](clients.patch).

```sh
itl ask clients/dependencies --draft imported --input early --save before
itl ask clients/dependencies --draft imported --save after
itl questions compare before after
itl questions diff clients/dependencies imported
```

The sender selected `features` at invocation. It is now the draft default.
The earlier input choice stayed with the saved answer. Resume installs no
evidence and edits no checkout files.

## Check the sources and handoff

In the trusted source checkout with the Git history available, run

```sh
python3 -I -S -B .itl/examples/consumers/check.py "$(command -v itl)"
```

This checks both inventories against [four pinned blobs](source-pins.json)
at the two revisions, including the development dependency. It runs
the transfer in two clean projects, checks the unresolved cases before
editing, recreates the patch and checks both adopted results after
removing the private draft. For the sender's independent source check
see [the first study](../manifests/README.md#check-against-the-originals).
