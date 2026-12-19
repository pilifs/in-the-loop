# Which tests left the default run?

A Rust test can carry a proof cost estimate while it still runs by
default. Find tests marked pending before a change, then check which
ones gained an ignore annotation. Requiring a pending marker in **both**
snapshots would drop the very tests we want to inspect.

## Prepare the evidence

Start in a trusted full checkout with the Git history, Python 3.11+
and the installed `itl` on PATH. The [adapter](project.py) reads three
pinned Git blobs and writes two inventories. Each keeps the same
before snapshot and pairs it with a different after snapshot.
No test, build or prover runs.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/suite.XXXXXXXX")
mkdir "$work/modules"
itl python --inference "$work/modules"
python3 -I -S -B .itl/examples/suite/project.py "$work/modules" "$work"
git init -q "$work/repo"
cp -R .itl/examples/suite "$work/repo/.itl"
cd "$work/repo"
itl questions bind suite "$work/change.jsonl"
itl questions bind suite "$work/later.jsonl" --input later
```

## Try the reader's question

Review [the private draft's patch](pending-ignore.patch) in this
disposable project. It adds only a declaration. The [manifest](project.toml)
holds two input pins and notes on the first input's fields.

```sh
git apply --check .itl/pending-ignore.patch
git apply .itl/pending-ignore.patch
itl ask suite/pending-ignore --save change
itl ask suite/pending-ignore --measure tier --save costs
itl questions compare change costs
itl ask suite/pending-ignore --input later --save later
itl questions compare change later
itl questions compare costs later --cross \
  --case '["lib/tests/application_core.rs","e1_a_consumed_return_value_and_a_declared_failure"]'
```

The [original test](https://github.com/pilifs/in-the-loop/blob/3dcd1a2b285fe5e97304450409283de4bc53044f/lib/tests/application_core.rs)
called `tool_tier!(pending)`. The [next version](https://github.com/pilifs/in-the-loop/blob/ea2e5c7efe8945a7d9b09c5f8ba19bf0a327416d/lib/tests/application_core.rs)
has an ignore annotation. Both cost inventories classify it as proof.
At the later cutoff the same test moved from Rust row index 330 to
395 in the inventory. Its file and name still identify it.

| After snapshot | Candidate cases | Pending before | Excluded | Unknown eligibility | Newly ignored | Tier changed among eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `ea2e5c7e` | 703 | 63 | 639 | 1 | 7 | 0 |
| `970785e0` | 1,182 | 63 | 639 | 480 | 7 | 0 |

The before snapshot `3dcd1a2b` has 702 Rust entries. At the first
comparison the new preparation proxy has no earlier row. At the
later cutoff there are 480 such keys. Each lacks the reading needed
to test eligibility. All 63 known members have partners at both cutoffs.
A rename can break this match. An annotation establishes intended
selection only. It cannot show which tests actually executed or passed.

## Make a private alternative

In the same checkout, try selecting tests pending **after** the change.
Save each answer under a fresh name.

```sh
itl questions fields --project suite
itl questions fields --project suite --template test ignored \
  --by file --by test --pair snapshot before after --also tier \
  --when after pending true --draft remaining trial
itl ask suite/remaining --draft trial --save pending
itl questions compare change pending
itl questions diff suite/remaining trial
```

Only 56 qualify. The seven disagreements disappear because they left
the population. From the full trusted checkout run
`python3 -I -S -B .itl/examples/suite/check.py "$(command -v itl)"`.
The [check](check.py) uses the installed product in a fresh Git project
and separately reads the Rust annotations for the 75 proof-tier tests
in twelve files at each pin. Its source reader assumes those particular
files and annotation layouts.
