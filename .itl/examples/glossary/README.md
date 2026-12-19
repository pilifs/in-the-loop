# Can readers find every example by technique?

An editor wants each listing to have a technique tag. The catalog makes
these tags optional. Check that expectation, then find the older listings
a reader might interpret differently after a change to the glossary.

## Prepare a private copy

Start at the root of a trusted full checkout with the installed `itl`,
Git and Python 3.11+. Review the [adapter](project.py) before running it.
It reads the tags and example metadata at two local Git revisions, checks
a digest covering the paths and contents, then writes two inventories.
No build or proof runs. The manifest has input names and pins alone.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/glossary.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
python3 -I -S -B .itl/examples/glossary/project.py "$work/modules" "$work"
git init -q "$work/repo"
mkdir "$work/repo/.itl" "$work/repo/service"
cp .itl/examples/glossary/project.toml "$work/repo/.itl/"
cp .itl/examples/glossary/findable.patch "$work/"
cd "$work/repo/service"
itl questions bind index "$work/earlier.jsonl" --input earlier
itl questions bind index "$work/later.jsonl"
```

## Try the editor's rule

```sh
itl questions fields --project index
itl questions fields --project index --template listing tagged --expect true --draft findable trial
itl ask index/findable --draft trial --input earlier --save prior
itl ask index/findable --draft trial --save current
itl questions compare prior current --upstream
itl questions compare prior current --upstream --case 124 --values-for technique/own-checker
```

In both snapshots the same 36 entries lack technique tags. The roster grows
from 141 to 143. New entries 142 and 143 both have a technique. The older
entries retain their tags. Yet 11 of them link to an edited definition.

For example, [listing 124](https://github.com/pilifs/in-the-loop/blob/110cf961f52f85f38d814e4151010cb40f786d08/examples/124-partitioner-rewritten-with-floormod-moves-every-negative-key/example.json)
carries `own-checker`. The [later glossary](https://github.com/pilifs/in-the-loop/blob/37dde1ffd907c1a531ad502c0e7a8abfe98b897a/examples/tags.json)
adds “the paths merged where they meet”. Before describing an older check
as having merged paths, consult its original execution record. These
inventories cover the technique index only. They cannot show which options
were active or whether someone reran the proof. They also omit other
editorial changes, including edits to the notes on 048 and 055.

## Leave a question for the next editor

Inspect the proposed declaration. The [reviewed patch](findable.patch)
adds a title, two examples and the distinction between the editor's
expectation and the catalog's rules. Apply it in the disposable repository.

```sh
itl questions diff index/findable trial
cd "$work/repo"
git apply --check "$work/findable.patch"
git apply "$work/findable.patch"
itl questions list
itl ask index/findable --case 001
itl questions verify prior
```

Share the manifest and reviewed question. Another checkout needs its own
bindings to the two matching inventories. Keep drafts and saved answers
private. To reproduce the [independent check](check.py), run
`python3 -I -S -B .itl/examples/glossary/check.py "$(command -v itl)"`
from the original full checkout. It reads each example directly from Git,
reconstructs the list of descriptions for each listing, and compares the
IDs and wording to both the installed answer and the Python calculation.

## Challenge the expectation on the original evidence

From the disposable repository, ask the narrower question of whether
the recorded state is permitted. The catalog accepts both true and false.

```sh
itl ask index/findable --input earlier --save first
itl questions challenge first --template > "$work/optional.json"
```

Edit the private file. Set `expected` to `[true, false]` and replace
`assumptions` with “Technique tags are optional. A missing measurement
stays unresolved.” Keep the original inventory and measurement fixed.

```sh
itl questions challenge first --with "$work/optional.json"
itl questions challenge first --with "$work/optional.json" --case 001
itl questions verify first
```

All 36 flags clear. Listing 001 still has no technique tag. Accepting
that state does nothing to make it easier to find by technique. The
original answer still replays with 36 exceptions. For an independent
identity check supply the separately retained answer pin to `verify`.
