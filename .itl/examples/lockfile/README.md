# Which workspace packages depend on serde through the engine?

Copy this directory as `.itl` into a disposable Git project. Try these with
the installed `itl`. Keep the answer pins separately. Choose fresh names
if you repeat the study.

```sh
itl ask deps/versions --input early --save early
itl ask deps/versions --save current
itl questions compare early current --case itl
```

All seven workspace package versions remain 0.1.0. Four packages have paths
both through and around `itl-engine`. Two have only a path through it,
including the engine itself. One has neither. The shortest bypass for `itl`
changes from `serde → itl-local → itl` to `serde → itl`. Look for link 6
in the second snapshot. The original indirect dependency still exists.
Check this independently with `itl ask global/trace --project deps --id itl`
and `itl ask global/references --project deps --id serde`.

Try a different assumption with `itl ask deps/versions --via serde_json --case itl-swarm`.
The [declaration](projects/deps/questions/versions.json) supplies the source.
Keep a private variation with `itl questions copy deps/versions trial`,
edit the `routes` table and inspect `itl questions diff deps/versions trial --as json`.

Each package record cites the original revision, lockfile and package. Both
lockfiles have unique package names. The checker will stop if it needs a
qualified ID. A lockfile can include optional dependencies and packages
for other platforms. This study cannot identify which features or crates a
particular build used.

## What changed under stacker?

A package can keep the same version and direct dependencies while its
inputs change. Ask a [version question](projects/stack/questions/versions.json)
about a second workspace. From the same disposable project run

```sh
itl ask stack/versions --input early --save before
itl ask stack/versions --save after
itl questions compare before after --case stacker --upstream
```

The two `lib/Cargo.lock` files both list stacker 0.1.25 and cc 1.10.0.
Follow `cc → stacker`. The earlier cc listed find-msvc-tools and shlex.
It now also lists jobserver and libc, at positions 1 and 2 counting
from zero. Stacker already listed libc directly.

The number of packages reached, including stacker, rises from 12 to 15.
Only jobserver is new to the inventory among the three newly reached
packages. The other two were present elsewhere. Follow
`r-efi → getrandom → jobserver → cc → stacker`. The new cadical package
has no path to stacker. The recorded edges say nothing about which
target or features a particular build used.

Try swapping the two saved names. Three packages leave the set. Both
answers still replay. To investigate another package, copy the question
privately and replace `stacker` under `roster` and `examples`, then update
the title and expected version. A direct [Python comparison](../../../core/engine/python/inference.md#compare-a-case-across-inventories)
can also start at any package without changing a declaration.

What if you start at each package's direct dependencies instead?
The [Python example](../../../core/engine/python/inference.md#compare-a-case-across-inventories)
uses that roster. For `jvmcontract` it finds one new dependency,
`cadical`. It also finds the change to `cc` through `stacker`,
one of seven dependencies still on the list.

## Check the pinned originals

Run from the full trusted in-the-loop checkout with the four pinned Git revisions.
This executes [check.py](check.py), rebuilds the inventories and independently
checks each shortest path by following the original dependency lists backwards.
For stacker it also checks both tables and every shared package’s input set.

```sh
modules=$(mktemp -d "$HOME/.cache/lock-reader.XXXXXXXX")
itl python --inference "$modules"
itl python --questions "$modules"
python3 -I -S -B .itl/examples/lockfile/check.py "$PWD" "$modules"
```
