# Would a length check catch a change in a character reference?

An editor is changing the table used to expand references like `&lang;`.
A colleague sent a count of the available records. Use that inventory
to check the **ordered Unicode code points**, then try a cheaper review
that compares only the length of each expansion.

## Prepare a handoff

In a trusted source checkout, with Python 3.11+, Git and `itl` on PATH,
run the [adapter](project.py) explicitly. It reads the installed
`html.entities` tables offline and checks the selected mappings against
two pins. It takes all `name2codepoint` entries and only `html5` names
ending in a semicolon. The manifest pins the resulting inventory.

```sh
umask 077
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/entities.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
python3 -I -S -B .itl/examples/entities/project.py "$work/modules" "$work/names.jsonl"
git init -q "$work/publisher"
mkdir -p "$work/publisher/.itl/questions"
cp .itl/questions/overview.json "$work/publisher/.itl/questions/"
cp .itl/examples/entities/{project.toml,printing.patch} "$work/"
cp "$work/project.toml" "$work/publisher/.itl/"
cd "$work/publisher"
itl questions bind entities "$work/names.jsonl"
expected=$(itl ask global/overview --project entities --save counts --json |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["saved"]["sha256"])')
itl questions verify counts --pin "$expected" --export "$work/prior.json"
cd "$work"
```

## Try a question without a binding

A recipient starts with the [manifest](project.toml), the two files and
the answer pin obtained independently. The shell above simulates that
exchange. The original overview counts 2,377 observations. Matching by
name gives a different denominator.

```sh
git init -q "$work/reader"
mkdir -p "$work/reader/.itl" "$work/reader/service"
cp "$work/project.toml" "$work/reader/.itl/"
cd "$work/reader/service"
source_args=(--file "$work/prior.json" --pin "$expected" --inventory "$work/names.jsonl")
itl questions verify "${source_args[@]}" --show
itl questions fields "${source_args[@]}" --values entity table
itl questions fields "${source_args[@]}" --template entity points --by name \
  --pair table legacy current --also length --draft entities/printing trial
itl ask entities/printing --draft trial "${source_args[@]}" --case lang --save printing
itl ask entities/printing --draft trial --answer printing --inventory "$work/names.jsonl" \
  --measure length --case AMP --save lengths
itl questions verify lengths --inventory "$work/names.jsonl" --case lang
itl questions compare printing lengths --case lang \
  --left-inventory "$work/names.jsonl" --right-inventory "$work/names.jsonl"
itl questions verify printing --inventory "$work/names.jsonl"
itl questions diff entities/printing trial
```

| Test | Same | Changed | No legacy entry |
| --- | ---: | ---: | ---: |
| Code points | 250 | 2 | 1,873 |
| Length | 252 | 0 | 1,873 |

For `lang`, Python's `name2codepoint["lang"]` gives U+2329 while
`html5["lang;"]` gives U+27E8. Both contain one code point.
The replay shows the saved length comparison and the question's
default code point comparison together.
For `rang`, U+232A becomes U+27E9. A length check misses both.
`AMP` only occurs in the second table. A lowercase `amp` entry
cannot settle that comparison. Names are case sensitive.

These are two mappings in the same Python installation. The study
cannot tell whether the editor uses either table, how a font draws
the characters or what readers see.

## Adopt the question

Review [the proposed patch](printing.patch). It keeps the reader's
calculation, clarifies the assumptions and includes `lang` and `AMP`.
A maintainer can run the adopted question on the received input
before deciding whether to bind that file locally.

```sh
cd "$work/reader"
git apply --check "$work/printing.patch"
git apply "$work/printing.patch"
itl questions list
itl ask entities/printing "${source_args[@]}" --save adopted
itl questions bind entities "$work/names.jsonl"
itl questions compare printing adopted
itl ask entities/printing --case rang
```

Back in the source checkout, run
`python3 -I -S -B .itl/examples/entities/check.py "$(command -v itl)"`.
It checks every name, expansion and missing entry using Python's
`entitydefs` and `html.unescape`, including the two-code-point `acE`.
These readers share the installed tables. This checks the projection
and the questions against Python, leaving conformance to any other
implementation open.
