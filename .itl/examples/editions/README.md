# Did a peer return a draft that already passed?

The [public Edition study](../../../loops/pelican-swarm-benchmark/edition.md)
records a word test before and after review. A draft needs at least
one occurrence of the required word and none of the forbidden one.
Start with a tally of **final** failures. Use the same inventory to
find a different kind of disagreement.

## Make an answer to hand off

From a trusted checkout with Python 3.11+, Git and `itl` on PATH,
run the original reader explicitly. The public inputs are the
[line counts](../../../loops/pelican-swarm-benchmark/edition-study/lines.csv)
and the parent scorecard. Use a new private directory.

```sh
umask 077
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/edition.XXXXXXXX")
loop=loops/pelican-swarm-benchmark
python3 -B "$loop/edition_review.py" "$loop/edition-study/lines.csv" \
  --pin c6f7f8f2eefbbe2f45c0b52a23cb0c39aabd0e1d989eb3adcdf0e117a5e9e9dd \
  --history "$work/edition.jsonl"
git init -q "$work/publisher"
mkdir "$work/publisher/.itl"
cp .itl/examples/editions/{project.toml,returns.patch} "$work/"
cp "$work/project.toml" "$work/publisher/.itl/"
cd "$work/publisher"
itl questions bind lines "$work/edition.jsonl"
itl questions fields --project lines --template edition final --expect true --draft word trial
expected=$(itl ask lines/word --draft trial --save first --json |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["saved"]["sha256"])')
itl questions verify first --pin "$expected" --export "$work/prior.json"
cd "$work"
```

## Follow a derived result

A recipient can start here outside Git with the two files and
`expected` set to the answer pin obtained independently. The shell
above simulates that exchange. The saved packet differs from the
JSON printed by the command.

```sh
itl questions verify --file prior.json --pin "$expected" --inventory edition.jsonl --show
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --id edition/pitch-029-Luna-named
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --id current/pitch-029
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --values edition review --where initial true
```

Of 1,900 final lines, 27 failed. For pitch 29 the source
`edition/words-v1` names a calculation. Its first line, peer check and
repair all cite [line 5, Luna.named](../../../loops/pelican-swarm-benchmark/edition-study/lines.csv#L5).
The current card requires *roll* and forbids *glide*. Neither occurs
in the draft or the repair according to the counts. That explains the
failed check. The text of the line and the peer's reasoning remain private.

## Did any passing draft fail after review?

Outside Git, start with the same two files and pin. Ask the original
question about the first line by making a separate declaration.

```sh
itl questions verify --file prior.json --pin "$expected" --inventory edition.jsonl --roster
itl questions verify --file prior.json --pin "$expected" --inventory edition.jsonl --members 2
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --id edition/pitch-947-Luna-plain
itl questions fields --file prior.json --pin "$expected" --inventory edition.jsonl \
  --template edition initial --expect true > initial.json
itl questions challenge --file prior.json --pin "$expected" --inventory edition.jsonl \
  --with initial.json --roster
```

Read **final on the left**, initial on the right. All 27 final
failures started as failures. For the last ID in group 2,
[line 191, Luna.plain](../../../loops/pelican-swarm-benchmark/edition-study/lines.csv#L191)
lists zero required words on both attempts. Another 663 lines failed
initially and passed at the end. The remaining 1,210 passed twice.
These counts cannot tell us why a peer returned a draft.

## Ask about the drafts that passed

Create a second worktree with just the manifest. Leave it unbound.
With an earlier answer, name the destination explicitly after `--draft`.

```sh
git init -q "$work/reader"
mkdir "$work/reader/.itl"
cp "$work/project.toml" "$work/reader/.itl/"
cd "$work/reader"
itl questions fields --file "$work/prior.json" --pin "$expected" --inventory "$work/edition.jsonl" \
  --template edition review --where initial true --expect '"return"' --group-by model \
  --draft lines/returned trial
itl questions challenge --file "$work/prior.json" --pin "$expected" --inventory "$work/edition.jsonl" \
  --draft lines/returned trial --save review
itl questions verify review --inventory "$work/edition.jsonl" --show
itl questions diff lines/returned trial
```

The reader chose `return` as the expected event to count. The 1,089
“unexpected” accepts include the Luna draft in
[line 3, Luna.named](../../../loops/pelican-swarm-benchmark/edition-study/lines.csv#L3).
The Haiku draft in that row also passed but was returned. In both
cells the required count was one, the forbidden count zero.

| Writer model | Passing drafts | Returned | Accepted |
| --- | ---: | ---: | ---: |
| Haiku | 664 | 121 | 543 |
| Luna | 546 | 0 | 546 |

The other 690 drafts failed the initial word test and fall outside
this question. The [plan](../../../loops/pelican-swarm-benchmark/edition-study/plan.md)
assigns the opposite model to check each draft. The comparison cannot
separate writer effects from peer effects or assess writing quality.

## Review and adopt

The [patch](returns.patch) keeps the reader's calculation and adds
a title, assumptions and two examples. Inspect it before applying.
Supply the approved inventory to ask the new question directly.

```sh
git apply --check "$work/returns.patch"
git apply "$work/returns.patch"
itl questions bind lines "$work/edition.jsonl"
itl ask lines/returned --save adopted
itl questions compare review adopted
itl questions fields --answer adopted --template edition review \
  --where initial true --where required 1 --expect '"return"' --group-by model \
  --draft lines/single trial
itl questions challenge adopted --draft lines/single trial --case edition/pitch-045-Haiku-push
```

All 1,210 cases agree after adoption. Counting only one occurrence
of the required word removes [pitch 45's Haiku push draft](../../../loops/pelican-swarm-benchmark/edition-study/lines.csv#L11)
and 190 others. The remaining returns are 102 of 553 and zero of 466.
From the original checkout, run
`python3 -I -S -B .itl/examples/editions/check.py "$(command -v itl)"`
to compare the exact cases and both groupings against the public CSV.
